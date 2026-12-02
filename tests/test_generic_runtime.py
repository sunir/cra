"""Generic review-required PDF intake and hash-pinned read/fill roundtrips."""

import hashlib
import json
from html import unescape
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

import pymupdf
import pdfplumber
import pytest
from jsonschema import Draft202012Validator
from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, DictionaryObject, NameObject, NumberObject, TextStringObject
from reportlab.pdfgen.canvas import Canvas

from cra_forms.catalog import describe_form
from cra_forms import generic_intake as generic_intake_module
from cra_forms.generic_intake import describe_intake, ingest_unclassified_pdf
from cra_forms.bilingual_pdf_rules import suggest_bilingual_pdf_rule_pairs
from cra_forms import harvest_index as harvest_module
from cra_forms import generic_runtime as generic_runtime_module
from cra_forms.ingest import ingest_pdf
from cra_forms.intake_coverage import intake_coverage_report
from cra_forms.geometry import pdf_rect_to_canonical_top_left
from cra_forms.pdf_geometry import PdfiumBackend, Rect, read_pdf_geometry, use_pdf_backend
from cra_forms.generic_runtime import (
    _xfa_choice_list_pdf_mapping, fill_intake_cells, fill_intake_fields,
    read_intake_cells, read_intake_document, read_intake_fields, read_intake_xfa_fields,
)
from cra_forms.static_discovery import (
    EXTRACTOR_VERSION as STATIC_LAYOUT_EXTRACTOR_VERSION,
    discover_static_layout,
    persist_static_layout_discovery,
)
from cra_forms.schema_validation import validate_contract
from cra_forms import __main__ as cli


ROOT = Path(__file__).parents[1]


def _reportlab_static_cell_pdf(path: Path, *, cropped: bool = False) -> None:
    """Write a small vector form fixture with a printed amount cell."""
    canvas = Canvas(str(path), pagesize=(300, 200))
    canvas.drawString(20, 200 - 101, "Amount")
    canvas.setLineWidth(0.7)
    canvas.rect(100, 200 - 110, 100, 25, stroke=1, fill=0)
    canvas.showPage()
    canvas.save()
    if cropped:
        reader = PdfReader(path)
        reader.pages[0].cropbox.lower_left = (10, 10)
        reader.pages[0].cropbox.upper_right = (290, 190)
        writer = PdfWriter()
        writer.add_page(reader.pages[0])
        cropped_path = path.with_name(path.stem + "-cropped.pdf")
        with cropped_path.open("wb") as stream:
            writer.write(stream)
        cropped_path.replace(path)


def _harvest_pinned_t2_form_id(tmp_path, monkeypatch, capsys, form_id):
    """Replay one bilingual T2 form-ID harvest using hash-checked CRA fixtures."""
    manifests = {}
    pdfs = {}
    for language in ("en", "fr"):
        source_dir = ROOT / f"data/sources/t2-indexed/{form_id}/{language}"
        manifest_path = next(source_dir.glob("*.manifest.json"))
        manifests[language] = json.loads(manifest_path.read_text(encoding="utf-8"))
        pdfs[language] = manifest_path.with_suffix("").with_suffix(".pdf")
        assert hashlib.sha256(pdfs[language].read_bytes()).hexdigest() == (
            manifests[language]["sha256"]
        )
    database = tmp_path / f"{form_id.lower()}-by-id.sqlite"

    def cache_fixture(source_path: Path, directory: Path, suffix: str, digest: str):
        assert hashlib.sha256(source_path.read_bytes()).hexdigest() == digest
        destination = directory / f"{digest}{suffix}"
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(source_path.read_bytes())
        return destination, digest

    def fetch_html(url, directory, **_kwargs):
        language = "fr" if "/fr/" in url else "en"
        localization = manifests[language]["localization_sources"][0]
        return cache_fixture(
            ROOT / localization["artifact_path"], Path(directory), ".html",
            localization["source_sha256"],
        )

    def fetch_pdf(url, directory, **_kwargs):
        language = next(
            lang for lang, manifest in manifests.items() if manifest["source_url"] == url
        )
        return cache_fixture(
            pdfs[language], Path(directory), ".pdf", manifests[language]["sha256"],
        )

    monkeypatch.setattr(harvest_module, "fetch_html", fetch_html)
    monkeypatch.setattr(harvest_module, "fetch_pdf", fetch_pdf)
    monkeypatch.setattr(sys, "argv", [
        "cra-forms", "harvest-cra-index", "--index-inventory",
        str(ROOT / "specs/evidence/discovery-cra-form-index.json"),
        "--database", str(database), "--artifact-dir", str(tmp_path / "artifacts"),
        "--form-id", form_id,
    ])
    cli.main()
    harvest_result = json.loads(capsys.readouterr().out)
    assert harvest_result["requested"] == 2
    assert harvest_result["status_counts"] == {"intake_complete": 2}
    by_language = {row["language"]: row for row in harvest_result["results"]}
    assert set(by_language) == {"en", "fr"}
    assert {lang: row["pdf_url"] for lang, row in by_language.items()} == {
        lang: manifest["source_url"] for lang, manifest in manifests.items()
    }
    return database, manifests, pdfs, by_language


def _harvest_pinned_bilingual_index_form(tmp_path, monkeypatch, capsys, source_path):
    """Select pinned English/French CRA index PDFs with the public harvest CLI."""
    source = json.loads(Path(source_path).read_text(encoding="utf-8"))
    localized = source["languages"]
    database = tmp_path / f"{source['form_id'].lower()}-indexed.sqlite"

    def cache_fixture(source_file, directory, suffix, digest):
        source_file = Path(source_file)
        assert hashlib.sha256(source_file.read_bytes()).hexdigest() == digest
        cached = Path(directory) / f"{digest}{suffix}"
        cached.parent.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(source_file.read_bytes())
        return cached, digest

    def fetch_landing(url, directory, **_kwargs):
        language = "fr" if "/fr/" in url else "en"
        item = localized[language]
        assert url == item["landing_url"]
        return cache_fixture(
            ROOT / item["landing_snapshot_path"], directory, ".html", item["landing_sha256"],
        )

    def fetch_pdf(url, directory, **_kwargs):
        language = next(lang for lang, item in localized.items() if item["pdf_url"] == url)
        item = localized[language]
        return cache_fixture(
            ROOT / item["pdf_path"], directory, ".pdf", item["pdf_sha256"],
        )

    monkeypatch.setattr(harvest_module, "fetch_html", fetch_landing)
    monkeypatch.setattr(harvest_module, "fetch_pdf", fetch_pdf)
    argv = [
        "cra-forms", "harvest-cra-index", "--index-inventory",
        str(ROOT / "specs/evidence/discovery-cra-form-index.json"),
        "--database", str(database), "--artifact-dir", str(tmp_path / "artifacts"),
        "--form-id", source["form_id"],
    ]
    for language, url in source.get("pdf_selection_overrides", {}).items():
        argv.extend(("--select-pdf", f"{source['form_id']}:{language}={url}"))
    purpose_source_map = source.get("purpose_source_map_path")
    if purpose_source_map:
        argv.extend(("--purpose-source-map", str(ROOT / purpose_source_map)))
    monkeypatch.setattr(sys, "argv", argv)
    cli.main()
    harvest = json.loads(capsys.readouterr().out)
    assert harvest["requested"] == 2
    assert harvest["status_counts"] == {"intake_complete": 2}
    by_language = {row["language"]: row for row in harvest["results"]}
    assert set(by_language) == {"en", "fr"}
    for language, row in by_language.items():
        assert row["pdf_url"] == localized[language]["pdf_url"]
        assert row["intake"]["sha256"] == localized[language]["pdf_sha256"]
        assert row["landing_page_purpose_candidate"] == localized[language]["purpose_candidate"]
    return database, source, by_language


def test_read_intake_cli_rejects_schema_invalid_runtime_result(tmp_path, monkeypatch, capsys):
    assert (ROOT / "specs/schemas/generic-intake-runtime-result.schema.json").read_bytes() == (
        ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json"
    ).read_bytes()
    monkeypatch.setattr(cli, "read_intake_document", lambda *args: {"operation": "read_intake_fields"})
    monkeypatch.setattr(sys, "argv", [
        "cra-forms", "read-intake", "--pdf", str(tmp_path / "filled.pdf"),
        "--database", str(tmp_path / "catalog.sqlite"), "--template-sha256", "a" * 64,
    ])

    with pytest.raises(SystemExit) as error:
        cli.main()

    assert error.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert json.loads(captured.err)["operation"] == "read_intake"


def test_rotated_generic_acroform_exposes_crop_relative_display_geometry(tmp_path):
    source = tmp_path / "rotated-source.pdf"
    canvas = Canvas(str(source), pagesize=(612, 792))
    canvas.acroForm.textfield(
        name="account_number", tooltip="Account number",
        x=100, y=652, width=120, height=20,
    )
    canvas.showPage()
    canvas.save()

    reader = PdfReader(source)
    reader.pages[0].cropbox.lower_left = (20, 30)
    reader.pages[0].cropbox.upper_right = (580, 750)
    reader.pages[0].rotate(90)
    transformed = PdfWriter()
    transformed.add_page(reader.pages[0])
    template = tmp_path / "rotated-cropped.pdf"
    with template.open("wb") as stream:
        transformed.write(stream)

    pdf_reader = PdfReader(template)
    pdf_page = pdf_reader.pages[0]
    raw_rect = list(map(float, pdf_page["/Annots"][0].get_object()["/Rect"]))
    crop = [float(pdf_page.cropbox.left), float(pdf_page.cropbox.bottom),
            float(pdf_page.cropbox.right), float(pdf_page.cropbox.top)]
    expected_display_bbox = pdf_rect_to_canonical_top_left(raw_rect, crop, 90)

    database = tmp_path / "geometry.sqlite"
    result = ingest_unclassified_pdf(template, database)
    described = describe_intake(database, sha256=result["sha256"])
    candidate = described["documents"][0]["field_candidates"][0]
    evidence = candidate["widget_candidates"][0]
    assert evidence["pdf_user_bbox"] == raw_rect
    assert evidence["pdf_user_bbox_coordinate_space"] == "pdf_user_space_bottom_left_points"
    assert evidence["display_bbox"] == expected_display_bbox
    assert evidence["display_bbox_coordinate_space"] == "crop_relative_top_left_rotated_pdf_points"
    page_geometry = described["documents"][0]["pages"][0]
    assert page_geometry["rotation"] == 90
    assert page_geometry["media_box_pdf_user_space"] == [0, 0, 612, 792]
    assert page_geometry["crop_box_pdf_user_space"] == crop

    readback = read_intake_fields(template, database, result["sha256"])
    runtime_evidence = readback["fields"][0]["evidence"][0]
    assert runtime_evidence["pdf_user_bbox"] == raw_rect
    assert runtime_evidence["display_bbox"] == expected_display_bbox
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    Draft202012Validator(runtime_schema).validate(readback)

    # Existing databases upgraded with nullable geometry columns remain usable;
    # missing legacy rectangles are explicit instead of mislabeled or fabricated.
    with sqlite3.connect(database) as db:
        db.execute("UPDATE intake_controls SET pdf_x0=NULL,pdf_y0=NULL,pdf_x1=NULL,pdf_y1=NULL,"
                   "display_x0=NULL,display_y0=NULL,display_x1=NULL,display_y1=NULL")
        db.execute("UPDATE intake_pages SET media_x0=NULL,media_y0=NULL,media_x1=NULL,media_y1=NULL,"
                   "crop_x0=NULL,crop_y0=NULL,crop_x1=NULL,crop_y1=NULL")
    legacy_description = describe_intake(database, sha256=result["sha256"])
    intake_schema = json.loads((ROOT / "cra_forms/schemas/generic-intake-result.schema.json").read_text())
    Draft202012Validator(intake_schema).validate(legacy_description)
    assert legacy_description["documents"][0]["pages"][0]["crop_box_pdf_user_space"] is None
    legacy_readback = read_intake_fields(template, database, result["sha256"])
    Draft202012Validator(runtime_schema).validate(legacy_readback)
    assert legacy_readback["fields"][0]["evidence"][0]["display_bbox"] is None


def test_xfa_choice_list_requires_exact_ordered_native_exports():
    field = {
        "input_type": "enum", "control_type": "choiceList",
        "dataset_match_status": "unique_name_candidate",
        "pdf_binding_status": "unique_widget_path_candidate",
        "pdf_field_candidates": ["province"], "widgets": [{"page_index": 0}],
        "options": [
            {"option_value": "AB", "option_label": "Alberta",
             "mapping_status": "mapped_by_xfa_saved_item_order",
             "extraction_method": "xfa-saved-values-labels-paired-order-v1"},
            {"option_value": "BC", "option_label": "British Columbia",
             "mapping_status": "mapped_by_xfa_saved_item_order",
             "extraction_method": "xfa-saved-values-labels-paired-order-v1"},
        ],
    }
    native_fields = {"province": {
        "/FT": "/Ch", "/Ff": 1 << 17,
        "/Opt": [["AB", "Alberta"], ["BC", "British Columbia"]],
    }}
    assert _xfa_choice_list_pdf_mapping(field, native_fields) == "province"
    field["options"] = list(reversed(field["options"]))
    assert _xfa_choice_list_pdf_mapping(field, native_fields) is None
    field["options"] = list(reversed(field["options"]))
    native_fields["province"]["/Ff"] |= 1 << 18
    assert _xfa_choice_list_pdf_mapping(field, native_fields) is None


def _make_text_form(path: Path) -> None:
    doc = pymupdf.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((30, 110), "Total amount")
    page.insert_text((329, 110), "$")
    amount = pymupdf.Widget()
    amount.field_name = "amount_1"
    amount.field_type = pymupdf.PDF_WIDGET_TYPE_TEXT
    amount.rect = pymupdf.Rect(340, 100, 420, 114)
    page.add_widget(amount)
    page.insert_text((426, 110), "1")
    page.insert_text((30, 150), "Recipient name")
    name = pymupdf.Widget()
    name.field_name = "recipient_name"
    name.field_type = pymupdf.PDF_WIDGET_TYPE_TEXT
    name.rect = pymupdf.Rect(150, 140, 280, 154)
    page.add_widget(name)
    page.insert_text((30, 190), "I certify this return")
    certify = pymupdf.Widget()
    certify.field_name = "certify"
    certify.field_type = pymupdf.PDF_WIDGET_TYPE_CHECKBOX
    certify.rect = pymupdf.Rect(20, 175, 30, 185)
    page.add_widget(certify)
    province = pymupdf.Widget()
    province.field_name = "province"
    province.field_type = pymupdf.PDF_WIDGET_TYPE_COMBOBOX
    province.rect = pymupdf.Rect(150, 175, 230, 190)
    province.choice_values = ["AB", "BC"]
    page.add_widget(province)
    page.insert_text((250, 190), "Residency status")
    for index in range(2):
        radio = pymupdf.Widget()
        radio.field_name = "residency_status"
        radio.field_type = pymupdf.PDF_WIDGET_TYPE_CHECKBOX
        radio.rect = pymupdf.Rect(250 + index * 20, 175, 260 + index * 20, 185)
        page.add_widget(radio)
    doc.save(path)
    doc.close()
    reader = PdfReader(path)
    writer = PdfWriter()
    writer.append(reader)
    province_field = (writer.get_fields() or {})["province"].indirect_reference.get_object()
    province_field[NameObject("/Opt")] = ArrayObject([
        ArrayObject([TextStringObject("AB"), TextStringObject("Alberta")]),
        ArrayObject([TextStringObject("BC"), TextStringObject("British Columbia")]),
    ])
    acroform = writer._root_object["/AcroForm"].get_object()
    radio_widgets = []
    for page_object in writer.pages:
        for reference in page_object.get("/Annots", []):
            annotation = reference.get_object()
            if annotation.get("/T") == "residency_status":
                radio_widgets.append(reference)
    assert len(radio_widgets) == 2
    acroform[NameObject("/Fields")] = ArrayObject([
        reference for reference in acroform["/Fields"]
        if reference.get_object().get("/T") != "residency_status"
    ])
    radio_parent = DictionaryObject({
        NameObject("/FT"): NameObject("/Btn"),
        NameObject("/Ff"): NumberObject(1 << 15),
        NameObject("/T"): TextStringObject("residency_status"),
        NameObject("/Opt"): ArrayObject([
            ArrayObject([TextStringObject("AB"), TextStringObject("Alberta")]),
            ArrayObject([TextStringObject("BC"), TextStringObject("British Columbia")]),
        ]),
        NameObject("/V"): NameObject("/Off"),
        NameObject("/Kids"): ArrayObject(radio_widgets),
    })
    radio_parent_ref = writer._add_object(radio_parent)
    for index, reference in enumerate(radio_widgets):
        kid = reference.get_object()
        for key in ("/T", "/FT", "/Ff", "/V", "/AS", "/_States_"):
            kid.pop(NameObject(key), None)
        kid[NameObject("/Parent")] = radio_parent_ref
        normal = kid["/AP"].get_object()["/N"].get_object()
        on_state = next(key for key in normal.keys() if str(key) != "/Off")
        on_stream = normal.pop(on_state)
        normal[NameObject("/A" if index == 0 else "/B")] = on_stream
    acroform["/Fields"].append(radio_parent_ref)
    paired_options = path.with_name(path.stem + "-paired.pdf")
    writer.write(paired_options)
    paired_options.replace(path)
    redrawn = path.with_name(path.stem + "-redrawn.pdf")
    with pymupdf.open(path) as finalized:
        finalized[0].draw_rect(pymupdf.Rect(450, 500, 550, 525), color=(0, 0, 0), width=0.7)
        finalized.save(redrawn, garbage=4, deflate=True)
    redrawn.replace(path)


def test_generic_acroform_cli_intake_read_fill_readback(tmp_path):
    pdf = tmp_path / "cra-style-form.pdf"
    _make_text_form(pdf)
    database = tmp_path / "intake.sqlite"
    intake = subprocess.run(
        [sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(pdf),
         "--database", str(database)], cwd=ROOT, capture_output=True, text=True, check=True,
    )
    digest = json.loads(intake.stdout)["sha256"]
    static_report = discover_static_layout(pdf.read_bytes())
    static_candidates = [item for page_result in static_report["pages"]
                         for item in page_result["candidates"]]
    assert static_candidates
    persist_static_layout_discovery(str(database), static_report)
    description = describe_intake(database, sha256=digest)
    fields = {item["source_ref"]: item for item in description["documents"][0]["field_candidates"]}
    assert description["documents"][0]["pdf"]["acroform_structure_sha256"]
    assert fields["amount_1"]["value_type_candidate"] == "decimal"
    assert fields["amount_1"]["candidate_role"] == "acroform_widget_candidate"
    assert fields["amount_1"]["printed_identifier"] == "1"
    assert fields["amount_1"]["localization"]["description_candidate"] == "Total amount"
    assert fields["amount_1"]["localization"]["localization_language_method"] == "candidate_label_language_cues_v2"
    assert fields["amount_1"]["review_status"] == "review_required"
    assert fields["recipient_name"]["localization"]["description_candidate"] == "Recipient name"

    blank = read_intake_fields(pdf, database, digest)
    result_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    Draft202012Validator.check_schema(result_schema)
    Draft202012Validator(result_schema).validate(blank)
    assert blank["status"] == "complete"
    assert read_intake_document(pdf, database)["document"]["template_sha256"] == digest
    blank_by_id = {field["candidate_id"]: field for field in blank["fields"]}
    amount_id = fields["amount_1"]["candidate_id"]
    name_id = fields["recipient_name"]["candidate_id"]
    certify_id = fields["certify"]["candidate_id"]
    province_id = fields["province"]["candidate_id"]
    radio_id = fields["residency_status"]["candidate_id"]
    assert fields["certify"]["value_type_candidate"] == "boolean"
    assert fields["province"]["value_type_candidate"] == "enum"
    assert fields["residency_status"]["value_type_candidate"] == "enum"
    assert all(field["value_status"] == "blank"
               for field in blank["fields"]
               if field["candidate_id"] not in {certify_id, radio_id})
    assert blank_by_id[certify_id]["value"] == "/Off"
    assert blank_by_id[amount_id]["localization_language_method"] == "candidate_label_language_cues_v2"
    assert blank_by_id[amount_id]["candidate_role"] == "acroform_widget_candidate"
    assert blank_by_id[certify_id]["value_status"] == "present"
    assert blank_by_id[radio_id]["value"] == "/Off"
    assert blank_by_id[radio_id]["value_status"] == "present"
    request = {
        "schema_version": "1", "template_sha256": digest,
        "values": {amount_id: "1234.50", name_id: "Alex Example", certify_id: "/Yes",
                   province_id: "BC", radio_id: "/B"},
    }
    request_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-fill-request.schema.json").read_text()
    )
    Draft202012Validator(request_schema).validate(request)
    request_path = tmp_path / "fill-request.json"
    request_path.write_text(json.dumps(request), encoding="utf-8")
    output_pdf = tmp_path / "filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake-fields", "--pdf", str(pdf),
         "--database", str(database), "--request", str(request_path), "--output", str(output_pdf)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    report = json.loads(filled.stdout)
    Draft202012Validator(result_schema).validate(report)
    assert report["status"] == "complete"
    assert report["semantic_mapping_status"] == "review_required"
    assert report["appearance_status"] == "not_independently_verified"
    assert report["document"]["output_sha256"] != digest
    assert {item["value"] for item in report["written"]} == {
        "1234.50", "Alex Example", "/Yes", "BC", "/B",
    }
    written_by_id = {item["candidate_id"]: item for item in report["written"]}
    assert written_by_id[amount_id]["localization_language_method"] == "candidate_label_language_cues_v2"
    assert written_by_id[amount_id]["candidate_role"] == "acroform_widget_candidate"
    assert written_by_id[name_id]["localization_language_method"] == "candidate_label_language_cues_v2"
    assert all(item["readback_value"] == item["value"] for item in report["written"])
    assert all(item["evidence"][0]["bbox"] for item in report["written"])

    readback = read_intake_fields(output_pdf, database, digest)
    Draft202012Validator(result_schema).validate(readback)
    observed = {field["candidate_id"]: field["value"] for field in readback["fields"]}
    assert observed == {amount_id: "1234.50", name_id: "Alex Example", certify_id: "/Yes",
                        province_id: "BC", radio_id: "/B"}
    automatic_readback = read_intake_document(output_pdf, database)
    Draft202012Validator(result_schema).validate(automatic_readback)
    assert automatic_readback["document"]["template_sha256"] == digest
    assert {field["candidate_id"]: field["value"] for field in automatic_readback["fields"]} == observed
    automatic_cli = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output_pdf),
         "--database", str(database), "--field", amount_id],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    assert json.loads(automatic_cli.stdout)["fields"][0]["value"] == "1234.50"

    duplicate_template = tmp_path / "same-layout-template.pdf"
    duplicate_writer = PdfWriter()
    duplicate_writer.append(PdfReader(pdf))
    duplicate_writer.add_metadata({"/Title": "Same widgets, separate source"})
    duplicate_writer.write(duplicate_template)
    duplicate_intake = ingest_unclassified_pdf(duplicate_template, database)
    assert duplicate_intake["sha256"] != digest
    unresolved_copy = tmp_path / "same-layout-unresolved.pdf"
    unresolved_writer = PdfWriter()
    unresolved_writer.append(PdfReader(pdf))
    unresolved_writer.add_metadata({"/Title": "Unindexed copy of same widgets"})
    unresolved_writer.write(unresolved_copy)
    with pytest.raises(ValueError, match="matches multiple intake templates"):
        read_intake_document(unresolved_copy, database)
    native_values = PdfReader(output_pdf).get_fields()
    assert str(native_values["amount_1"]["/V"]) == "1234.50"
    assert str(native_values["recipient_name"]["/V"]) == "Alex Example"
    assert str(native_values["certify"]["/V"]) == "/Yes"
    assert str(native_values["certify"].indirect_reference.get_object()["/AS"]) == "/Yes"
    assert str(native_values["province"]["/V"]) == "BC"
    assert str(native_values["residency_status"]["/V"]) == "/B"
    radio_kids = native_values["residency_status"].indirect_reference.get_object()["/Kids"]
    assert [str(kid.get_object()["/AS"]) for kid in radio_kids] == ["/Off", "/B"]
    checkbox_read = next(item for item in readback["fields"] if item["candidate_id"] == certify_id)
    assert [option["value"] for option in checkbox_read["state_options"]] == ["/Yes", "/Off"]
    province_read = next(item for item in readback["fields"] if item["candidate_id"] == province_id)
    assert [(option["value"], option["label"]) for option in province_read["state_options"]] == [
        ("AB", "Alberta"), ("BC", "British Columbia"),
    ]
    radio_read = next(item for item in readback["fields"] if item["candidate_id"] == radio_id)
    assert [(option["value"], option["label"], option["pdf_option_export"])
            for option in radio_read["state_options"]] == [
        ("/Off", None, None), ("/A", "Alberta", "AB"), ("/B", "British Columbia", "BC"),
    ]

    invalid_choice_output = tmp_path / "invalid-choice.pdf"
    with pytest.raises(ValueError, match="raw choice options"):
        fill_intake_fields(pdf, database, digest, {province_id: "ON"}, invalid_choice_output)
    assert not invalid_choice_output.exists()

    auto_read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output_pdf),
         "--database", str(database), "--template-sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    auto_read_result = json.loads(auto_read.stdout)
    assert auto_read_result["operation"] == "read_intake_fields"
    assert next(item for item in auto_read_result["fields"]
                if item["candidate_id"] == radio_id)["value"] == "/B"

    auto_fill_request = tmp_path / "auto-fill-request.json"
    auto_fill_request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest,
        "values": {radio_id: "/A"},
    }), encoding="utf-8")
    auto_fill_output = tmp_path / "auto-filled.pdf"
    auto_fill = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(auto_fill_request),
         "--output", str(auto_fill_output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    assert json.loads(auto_fill.stdout)["written"][0]["readback_value"] == "/A"

    mixed_request = tmp_path / "mixed-auto-fill.json"
    mixed_request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest,
        "values": {radio_id: "/A", static_candidates[0]["candidate_id"]: "12"},
    }), encoding="utf-8")
    mixed_output = tmp_path / "mixed-auto-filled.pdf"
    mixed_fill = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(mixed_request), "--output", str(mixed_output)],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert mixed_fill.returncode == 2
    assert "cannot mix candidate IDs" in mixed_fill.stderr
    assert not mixed_output.exists()

    first_radio_output = tmp_path / "filled-radio-first.pdf"
    first_radio_report = fill_intake_fields(pdf, database, digest, {radio_id: "/A"}, first_radio_output)
    assert first_radio_report["written"][0]["readback_value"] == "/A"
    first_radio = (PdfReader(first_radio_output).get_fields() or {})["residency_status"]
    assert str(first_radio["/V"]) == "/A"
    assert [str(kid.get_object()["/AS"])
            for kid in first_radio.indirect_reference.get_object()["/Kids"]] == ["/A", "/Off"]

    off_radio_output = tmp_path / "filled-radio-off.pdf"
    off_radio_report = fill_intake_fields(pdf, database, digest, {radio_id: "/Off"}, off_radio_output)
    assert off_radio_report["written"][0]["readback_value"] == "/Off"
    off_radio = (PdfReader(off_radio_output).get_fields() or {})["residency_status"]
    assert str(off_radio["/V"]) == "/Off"
    assert [str(kid.get_object()["/AS"]) for kid in off_radio.indirect_reference.get_object()["/Kids"]] == [
        "/Off", "/Off",
    ]

    off_output = tmp_path / "filled-unchecked.pdf"
    off_report = fill_intake_fields(pdf, database, digest, {certify_id: "/Off"}, off_output)
    assert off_report["written"][0]["readback_value"] == "/Off"
    off_native = (PdfReader(off_output).get_fields() or {})["certify"]
    assert str(off_native["/V"]) == "/Off"
    assert str(off_native.indirect_reference.get_object()["/AS"]) == "/Off"


def test_generic_acroform_runtime_rejects_wrong_hash_and_bad_decimal_before_write(tmp_path):
    pdf = tmp_path / "cra-style-form.pdf"
    _make_text_form(pdf)
    database = tmp_path / "intake.sqlite"
    result = ingest_unclassified_pdf(pdf, database)
    fields = describe_intake(database, sha256=result["sha256"])["documents"][0]["field_candidates"]
    amount = next(item for item in fields if item["source_ref"] == "amount_1")
    output = tmp_path / "must-not-exist.pdf"
    with pytest.raises(ValueError, match="plain decimal string"):
        fill_intake_fields(pdf, database, result["sha256"], {amount["candidate_id"]: "1,234.50"}, output)
    assert not output.exists()
    changed = tmp_path / "changed.pdf"
    writer = PdfWriter()
    writer.append(PdfReader(pdf))
    writer.add_metadata({"/Title": "different source"})
    with changed.open("wb") as stream:
        writer.write(stream)
    with pytest.raises(ValueError, match="exact hash-pinned blank template"):
        fill_intake_fields(changed, database, result["sha256"], {amount["candidate_id"]: "2.00"}, output)
    assert not output.exists()


@pytest.mark.parametrize(("language", "sha256"), [
    ("en", "1a94cb985e5f42cb2d1de1b74b58717c664698c65000430118742089dbc1ef2d"),
    ("fr", "08d4a305536a0aeeb346b036c43ff79d517c47ec88608c2eefcf4806be7da916"),
])
def test_generic_t1259_capability_routed_cli_roundtrip(tmp_path, language, sha256):
    pdf = ROOT / "tests/fixtures/t1259" / f"{language}.pdf"
    assert pdf.is_file()
    database = tmp_path / f"t1259-{language}.sqlite"
    intake = subprocess.run(
        [sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(pdf),
         "--database", str(database)], cwd=ROOT, capture_output=True, text=True, check=True,
    )
    intake_result = json.loads(intake.stdout)
    assert intake_result["sha256"] == sha256
    description = describe_intake(database, sha256=sha256)["documents"][0]
    candidate = next(item for item in description["field_candidates"]
                     if item["printed_identifier"] == "1"
                     and item["value_type_candidate"] == "decimal")

    read_process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", sha256],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank = json.loads(read_process.stdout)
    assert blank["operation"] == "read_intake_fields"
    assert len(blank["fields"]) == intake_result["acroform_field_count"]
    assert sum(field["value_status"] == "unsupported" for field in blank["fields"]) == 4

    request = tmp_path / f"t1259-{language}-fill.json"
    request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": sha256,
        "values": {candidate["candidate_id"]: "1234.56"},
    }), encoding="utf-8")
    output = tmp_path / f"t1259-{language}-filled.pdf"
    fill_process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    filled = json.loads(fill_process.stdout)
    assert filled["written"][0]["candidate_id"] == candidate["candidate_id"]
    assert filled["written"][0]["readback_value"] == "1234.56"
    assert filled["written"][0]["evidence"][0]["bbox"]


def test_generic_static_cell_cli_fill_readback_without_semantic_mapping(tmp_path):
    pdf = tmp_path / "cra-static-form.pdf"
    canvas = Canvas(str(pdf), pagesize=(300, 200))
    canvas.drawString(20, 200 - 101, "Amount")
    canvas.setLineWidth(0.7)
    canvas.rect(100, 200 - 110, 100, 25, stroke=1, fill=0)
    canvas.showPage()
    canvas.save()
    database = tmp_path / "intake.sqlite"
    intake = subprocess.run(
        [sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(pdf),
         "--database", str(database), "--include-static-layout"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    intake = json.loads(intake.stdout)
    described = subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", intake["sha256"]],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    description = json.loads(described.stdout)["documents"][0]
    assert description["pdf"]["static_layout_structure_sha256"]
    candidate = description["static_layout"]["pages"][0]["candidates"][0]
    assert candidate["value_type_guess"] == "decimal"
    assert candidate["review_status"] == "review_required"
    assert candidate["writable"] is False

    result_schema = json.loads((ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text())
    Draft202012Validator.check_schema(result_schema)
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", intake["sha256"],
         "--field", candidate["candidate_id"]],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank = json.loads(blank.stdout)
    Draft202012Validator(result_schema).validate(blank)
    assert blank["fields"][0]["value_status"] == "blank"

    request = {"schema_version": "1", "template_sha256": intake["sha256"],
               "values": {candidate["candidate_id"]: "42.75"}}
    request_path = tmp_path / "fill-cells.json"
    request_path.write_text(json.dumps(request), encoding="utf-8")
    output = tmp_path / "filled-static.pdf"
    result = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake-cells", "--pdf", str(pdf),
         "--database", str(database), "--request", str(request_path), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    result = json.loads(result.stdout)
    Draft202012Validator(result_schema).validate(result)
    assert result["status"] == "complete"
    assert result["semantic_mapping_status"] == "review_required"
    assert result["written"][0]["readback_value"] == "42.75"
    assert result["written"][0]["evidence"][0]["bbox"] == candidate["bbox"]
    (filled_page,) = read_pdf_geometry(output.read_bytes(), page_indices=[0])
    assert "42.75" in filled_page.text_in_rect(Rect(*candidate["bbox"]))
    read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake-cells", "--pdf", str(output),
         "--database", str(database), "--template-sha256", intake["sha256"],
         "--field", candidate["candidate_id"]],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    readback = json.loads(read.stdout)
    Draft202012Validator(result_schema).validate(readback)
    assert readback["operation"] == "read_intake_cells"
    assert readback["fields"][0]["value"] == "42.75"

    auto_read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    assert json.loads(auto_read.stdout)["operation"] == "read_intake_cells"
    auto_request = tmp_path / "auto-fill-cells.json"
    auto_request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": intake["sha256"],
        "values": {candidate["candidate_id"]: "84.25"},
    }), encoding="utf-8")
    auto_output = tmp_path / "auto-filled-static.pdf"
    auto_fill = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(auto_request), "--output", str(auto_output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    assert json.loads(auto_fill.stdout)["written"][0]["readback_value"] == "84.25"


@pytest.mark.parametrize("language", ("en", "fr"))
def test_real_t1_standard_print_static_candidate_cli_roundtrip(tmp_path, language):
    """The generic vector-cell adapter reads and writes a real static CRA return."""
    pdf = ROOT / f"data/sources/t1-national/5000-r-25{'e' if language == 'en' else 'f'}.pdf"
    database = tmp_path / f"standard-print-{language}.sqlite"
    intake = subprocess.run(
        [sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(pdf),
         "--database", str(database), "--form-id", "T1-5000-R-2025-standard-print",
         "--language", language, "--include-static-layout"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    intake_result = json.loads(intake.stdout)
    validate_contract(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-ingest-result.schema.json").read_text()
    ), intake_result)
    assert intake_result["acroform_field_count"] == 0
    assert intake_result["xfa_field_count"] == 0
    assert intake_result["static_layout"]["candidate_count"] > 250
    digest = intake_result["sha256"]

    described = subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
         str(database), "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    document = json.loads(described.stdout)["documents"][0]
    assert document["identity"]["source_language"] == language
    assert len(document["static_layout"]["pages"]) == 8
    candidates = [{**candidate, "page_index": page["page_index"]}
                  for page in document["static_layout"]["pages"]
                  for candidate in page["candidates"]]
    first_name_label = {"en": "First name", "fr": "Prénom"}[language]
    first_name = next(candidate for candidate in candidates
                      if candidate["label_text_candidate"] == first_name_label)
    assert first_name["value_type_guess"] == "text"
    assert first_name["review_status"] == "review_required"
    if language == "en":
        field = next(candidate for candidate in candidates
                     if "Name of tax professional:" in candidate["label_text_candidate"]
                     and candidate["value_type_guess"] == "text")
        # The name cell and telephone cell are separate vector boxes. Keep the
        # label on the left of the selected cell; do not absorb the adjacent
        # telephone label into the name field.
        expected_label = "Name of tax professional:"
        value = "Alex Test"
    else:
        field = next(candidate for candidate in candidates
                     if candidate["label_text_candidate"] == "Nom du fiscaliste :"
                     and candidate["value_type_guess"] == "text")
        expected_label = "Nom du fiscaliste :"
        value = "Alex Essai"
    assert field["label_text_candidate"] == expected_label
    assert field["review_status"] == "review_required"
    assert field["writable"] is False
    assert field["coordinate_space"] == "page_top_left_points"
    assert field["bbox"][2] > field["bbox"][0]
    assert field["bbox"][3] > field["bbox"][1]

    result_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest,
         "--field", field["candidate_id"]],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(result_schema, blank_result)
    assert blank_result["operation"] == "read_intake_cells"
    assert blank_result["fields"][0]["value_status"] == "blank"
    assert blank_result["fields"][0]["evidence"][0]["bbox"] == field["bbox"]

    request_path = tmp_path / f"static-fill-{language}.json"
    request_path.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest,
        "values": {field["candidate_id"]: value},
    }), encoding="utf-8")
    output = tmp_path / f"standard-print-{language}-filled.pdf"
    fill = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(request_path), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(fill.stdout)
    validate_contract(result_schema, fill_result)
    assert fill_result["written"][0]["candidate_id"] == field["candidate_id"]
    assert fill_result["written"][0]["readback_value"] == value
    assert fill_result["written"][0]["mapping_review_status"] == "review_required"
    with pymupdf.open(pdf) as original, pymupdf.open(output) as filled:
        clip = pymupdf.Rect(*field["bbox"])
        matrix = pymupdf.Matrix(3, 3)
        original_pixels = original[field["page_index"]].get_pixmap(
            matrix=matrix, clip=clip, alpha=False,
        ).samples
        filled_pixels = filled[field["page_index"]].get_pixmap(
            matrix=matrix, clip=clip, alpha=False,
        ).samples
        assert filled_pixels != original_pixels

    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest,
         "--field", field["candidate_id"]],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(result_schema, read_result)
    assert read_result["fields"][0]["value"] == value
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_generic_static_cell_fill_rejects_hash_mismatch_before_output(tmp_path):
    pdf = tmp_path / "cra-static-form.pdf"
    _reportlab_static_cell_pdf(pdf)
    database = tmp_path / "intake.sqlite"
    intake = ingest_unclassified_pdf(pdf, database)
    persist_static_layout_discovery(str(database), discover_static_layout(pdf.read_bytes()))
    candidate = discover_static_layout(pdf.read_bytes())["pages"][0]["candidates"][0]
    changed = tmp_path / "changed.pdf"
    writer = PdfWriter()
    writer.append(PdfReader(pdf))
    writer.add_metadata({"/Title": "changed"})
    with changed.open("wb") as stream:
        writer.write(stream)
    output = tmp_path / "must-not-exist.pdf"
    with pytest.raises(ValueError, match="exact hash-pinned blank template"):
        fill_intake_cells(changed, database, intake["sha256"],
                          {candidate["candidate_id"]: "12.50"}, output)
    assert not output.exists()


def test_generic_static_cell_fill_maps_cropped_page_coordinates(tmp_path):
    pdf = tmp_path / "cra-cropped-form.pdf"
    _reportlab_static_cell_pdf(pdf, cropped=True)

    database = tmp_path / "intake.sqlite"
    intake = ingest_unclassified_pdf(pdf, database)
    report = discover_static_layout(pdf.read_bytes())
    persist_static_layout_discovery(str(database), report)
    candidate = report["pages"][0]["candidates"][0]
    output = tmp_path / "filled-cropped.pdf"
    with use_pdf_backend(PdfiumBackend()):
        result = fill_intake_cells(
            pdf, database, intake["sha256"], {candidate["candidate_id"]: "42.75"}, output,
        )
    assert result["written"][0]["readback_value"] == "42.75"
    with use_pdf_backend(PdfiumBackend()):
        pdfium_result = read_intake_cells(
            output, database, intake["sha256"], [candidate["candidate_id"]],
        )
    assert pdfium_result["fields"][0]["value"] == "42.75"
    with pdfplumber.open(output) as filled:
        assert filled.pages[0].rotation == 0
        x0, y0, x1, y1 = candidate["bbox"]
        assert "42.75" in (filled.pages[0].crop((x0 + 10, y0 + 10, x1 + 10, y1 + 10)).extract_text() or "")


def test_generic_static_cell_ocr_reads_candidate_box_and_reports_unavailable(
    tmp_path, monkeypatch, capsys,
):
    pdf = tmp_path / "cra-static-form.pdf"
    _reportlab_static_cell_pdf(pdf)

    database = tmp_path / "intake.sqlite"
    intake = ingest_unclassified_pdf(pdf, database)
    report = discover_static_layout(pdf.read_bytes())
    persist_static_layout_discovery(str(database), report)
    candidate = report["pages"][0]["candidates"][0]

    def recognize_known_value(_path, _page_index, _language, *, dpi=300):
        # Stand in for positioned Tesseract TSV words from the PDFium render.
        return "42.75", [{"bbox": candidate["bbox"], "text": "42.75"}]

    monkeypatch.setattr(generic_runtime_module, "_ocr_page_words", recognize_known_value)
    result = read_intake_cells(
        pdf, database, intake["sha256"], [candidate["candidate_id"]], ocr=True,
    )
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    Draft202012Validator(runtime_schema).validate(result)
    assert result["status"] == "complete"
    assert result["fields"][0]["value"] == "42.75"
    assert result["fields"][0]["value_extraction_method"] == "tesseract_ocr"

    monkeypatch.setattr(sys, "argv", [
        "cra-forms", "read-intake", "--pdf", str(pdf), "--database", str(database),
        "--template-sha256", intake["sha256"], "--field", candidate["candidate_id"],
        "--ocr", "--ocr-language", "fra",
    ])
    cli.main()
    cli_result = json.loads(capsys.readouterr().out)
    Draft202012Validator(runtime_schema).validate(cli_result)
    assert cli_result["fields"][0]["value"] == "42.75"
    assert cli_result["fields"][0]["value_extraction_method"] == "tesseract_ocr"

    def unavailable(_path, _page_index, _language, *, dpi=300):
        raise RuntimeError("Tesseract is not installed")

    monkeypatch.setattr(generic_runtime_module, "_ocr_page_words", unavailable)
    failed = read_intake_cells(
        pdf, database, intake["sha256"], [candidate["candidate_id"]], ocr=True,
    )
    Draft202012Validator(runtime_schema).validate(failed)
    assert failed["status"] == "partial"
    assert failed["fields"][0]["value_status"] == "unreadable"
    assert failed["fields"][0]["value_extraction_method"] == "ocr_unavailable"
    assert failed["issues"][0]["code"] == "ocr_unavailable"


def test_generic_t2_xfa_cli_intake_read_fill_readback(tmp_path):
    pdf = ROOT / "data/sources/t2/t2-fill-26e.pdf"
    database = tmp_path / "t2-generic.sqlite"
    intake = subprocess.run(
        [sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(pdf),
         "--database", str(database)], cwd=ROOT, capture_output=True, text=True, check=True,
    )
    digest = json.loads(intake.stdout)["sha256"]
    intake_description = describe_intake(database, sha256=digest)
    intake_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-result.schema.json").read_text()
    )
    Draft202012Validator.check_schema(intake_schema)
    Draft202012Validator(intake_schema).validate(intake_description)
    description = intake_description["documents"][0]
    candidate = next(field for field in description["field_candidates"]
                     if field["source_ref"] == "form1.Page1.ID_Sub.Left_sub.Field_011")
    assert candidate["candidate_id"] == "xfa:00009"
    assert candidate["dataset_status"] == "unique_name_candidate"
    assert candidate["dataset_path_candidate"] == candidate["source_ref"]
    assert candidate["native_pdf_field_candidates"] == [
        "form1[0].Page1[0].ID_Sub[0].Left_sub[0].Field_011[0]"
    ]
    assert candidate["widget_candidates"][0]["bbox_coordinate_space"] == \
        "pymupdf_page_top_left_points"
    assert description["pdf"]["xfa_template_sha256"]
    native_only_candidate = next(field for field in description["field_candidates"]
                                 if field["candidate_id"] == "xfa:00004")
    assert native_only_candidate["dataset_status"] == "explicit_no_bind"
    assert native_only_candidate["pdf_binding_status"] == "unique_widget_path_candidate"
    with pytest.raises(ValueError, match="template packet differs"):
        read_intake_xfa_fields(
            ROOT / "data/sources/t2/t2-fill-26f.pdf", database, digest,
            [candidate["candidate_id"]],
        )

    # Simulate an older harvested DB. Runtime should add the fingerprint column
    # and derive it from the original PDF only after verifying its full hash.
    with sqlite3.connect(database) as db:
        db.execute("ALTER TABLE intake_documents DROP COLUMN xfa_template_sha256")

    result_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    Draft202012Validator.check_schema(result_schema)
    blank_read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake-xfa", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest,
         "--field", candidate["candidate_id"]],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank = json.loads(blank_read.stdout)
    Draft202012Validator(result_schema).validate(blank)
    assert blank["fields"][0]["value_status"] == "blank"
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT xfa_template_sha256 FROM intake_documents WHERE sha256=?", (digest,),
        ).fetchone()[0]
    all_read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake-xfa", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    all_fields = json.loads(all_read.stdout)
    Draft202012Validator(result_schema).validate(all_fields)
    assert len(all_fields["fields"]) == json.loads(intake.stdout)["xfa_field_count"]
    assert all_fields["status"] == "partial"
    assert any(field["value_status"] == "unsupported" for field in all_fields["fields"])

    choice_candidate = next(field for field in description["field_candidates"]
                            if field["source_ref"] ==
                            "form1.Page1.ID_Sub.Left_sub.RadioButtonGroup_010")
    auto_read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest,
         "--field", candidate["candidate_id"]],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    assert json.loads(auto_read.stdout)["operation"] == "read_intake_xfa_fields"

    native_only_request = tmp_path / "t2-native-only.json"
    native_only_request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest,
        "values": {native_only_candidate["candidate_id"]: "Suite 200"},
    }), encoding="utf-8")
    native_only_output = tmp_path / "t2-native-only-filled.pdf"
    native_only_process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(native_only_request),
         "--output", str(native_only_output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    native_only_result = json.loads(native_only_process.stdout)
    Draft202012Validator(result_schema).validate(native_only_result)
    assert native_only_result["written"][0]["dataset_path_candidate"] is None
    assert native_only_result["written"][0]["native_pdf_field_name"] == \
        native_only_candidate["native_pdf_field_candidates"][0]
    assert native_only_result["written"][0]["native_pdf_field_readback"] == "Suite 200"
    bound_dataset_readback = read_intake_xfa_fields(
        native_only_output, database, digest, [candidate["candidate_id"]],
    )
    assert bound_dataset_readback["fields"][0]["value_status"] == "blank"
    choice_read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake-xfa", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest,
         "--field", choice_candidate["candidate_id"]],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    choice_blank = json.loads(choice_read.stdout)
    Draft202012Validator(result_schema).validate(choice_blank)
    choice_field = choice_blank["fields"][0]
    assert choice_field["value_status"] == "blank"
    assert [(item["value"], item["label"]) for item in choice_field["state_options"]] == [
        ("1", "Yes"), ("2", "No"),
    ]
    choice_request_path = tmp_path / "t2-choice.json"
    choice_request_path.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest,
        "values": {choice_candidate["candidate_id"]: "1"},
    }), encoding="utf-8")
    choice_output = tmp_path / "t2-choice-filled.pdf"
    choice_result = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake-xfa", "--pdf", str(pdf),
         "--database", str(database), "--request", str(choice_request_path),
         "--output", str(choice_output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    choice_filled = json.loads(choice_result.stdout)
    Draft202012Validator(result_schema).validate(choice_filled)
    assert choice_filled["written"][0]["readback_value"] == "1"
    native_choice_name = choice_filled["written"][0]["native_pdf_field_name"]
    assert native_choice_name == choice_candidate["native_pdf_field_candidates"][0]
    assert choice_filled["written"][0]["native_pdf_field_readback"] == "/0"
    assert (PdfReader(choice_output, strict=True).get_fields() or {})[native_choice_name]["/V"] == "/0"
    no_request_path = tmp_path / "t2-choice-no.json"
    no_request_path.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest,
        "values": {choice_candidate["candidate_id"]: "2"},
    }), encoding="utf-8")
    no_output = tmp_path / "t2-choice-no-filled.pdf"
    no_result = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake-xfa", "--pdf", str(pdf),
         "--database", str(database), "--request", str(no_request_path),
         "--output", str(no_output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    no_filled = json.loads(no_result.stdout)
    assert no_filled["written"][0]["readback_value"] == "2"
    assert no_filled["written"][0]["native_pdf_field_name"] == native_choice_name
    assert no_filled["written"][0]["native_pdf_field_readback"] == "/1"
    assert (PdfReader(no_output, strict=True).get_fields() or {})[native_choice_name]["/V"] == "/1"

    auto_xfa_request = tmp_path / "t2-auto-fill.json"
    auto_xfa_request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest,
        "values": {candidate["candidate_id"]: "123 Generic Router Street"},
    }), encoding="utf-8")
    auto_xfa_output = tmp_path / "t2-auto-filled.pdf"
    auto_xfa = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(auto_xfa_request),
         "--output", str(auto_xfa_output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    assert json.loads(auto_xfa.stdout)["written"][0]["readback_value"] == \
        "123 Generic Router Street"

    request_path = tmp_path / "t2-fill.json"
    request_path.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest,
        "values": {candidate["candidate_id"]: "123 Example Street"},
    }), encoding="utf-8")
    output = tmp_path / "t2-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake-xfa", "--pdf", str(pdf),
         "--database", str(database), "--request", str(request_path), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    Draft202012Validator(result_schema).validate(fill_result)
    assert fill_result["written"][0]["readback_value"] == "123 Example Street"
    assert fill_result["written"][0]["native_pdf_field_readback"] == "123 Example Street"
    assert fill_result["written"][0]["evidence"][0]["bbox"]
    assert fill_result["semantic_mapping_status"] == "review_required"
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake-xfa", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest,
         "--field", candidate["candidate_id"]],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    observed = json.loads(readback.stdout)
    Draft202012Validator(result_schema).validate(observed)
    assert observed["fields"][0]["value"] == "123 Example Street"

    french_pdf = ROOT / "data/sources/t2/t2-fill-26f.pdf"
    french_database = tmp_path / "t2-generic-fr.sqlite"
    french_intake = subprocess.run(
        [sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(french_pdf),
         "--database", str(french_database)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    french_digest = json.loads(french_intake.stdout)["sha256"]
    french_description = describe_intake(french_database, sha256=french_digest)
    Draft202012Validator(intake_schema).validate(french_description)
    french_document = french_description["documents"][0]
    french_candidate = next(field for field in french_document["field_candidates"]
                            if field["source_ref"] == "form1.Page1.ID_sub.Left_sub.Field_011")
    assert french_candidate["localization"]["language"] == "fr"
    assert "Adresse du siège social" in french_candidate["localization"]["description_candidate"]
    french_value = "123 rue Exemple"
    french_request_path = tmp_path / "t2-fill-fr.json"
    french_request_path.write_text(json.dumps({
        "schema_version": "1", "template_sha256": french_digest,
        "values": {french_candidate["candidate_id"]: french_value},
    }), encoding="utf-8")
    french_output = tmp_path / "t2-filled-fr.pdf"
    french_filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake-xfa", "--pdf", str(french_pdf),
         "--database", str(french_database), "--request", str(french_request_path),
         "--output", str(french_output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    french_result = json.loads(french_filled.stdout)
    Draft202012Validator(result_schema).validate(french_result)
    assert french_result["written"][0]["readback_value"] == french_value


@pytest.mark.parametrize(("language", "suffix", "expected_label"), [
    ("en", "e", "Identification. First name."),
    ("fr", "f", "Identification. Prénom."),
])
def test_generic_t1_xfa_cli_intake_fill_readback(tmp_path, monkeypatch, language, suffix,
                                                  expected_label):
    """A manifest-free T1 intake can fill/read a localized candidate by evidence ID."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    pdf = ROOT / f"data/sources/t1-national/5000-r-fill-25{suffix}.pdf"
    database = tmp_path / f"t1-generic-{language}.sqlite"
    intake = subprocess.run(
        [sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(pdf),
         "--database", str(database), "--form-id", "5000-R", "--language", language],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    intake_result = json.loads(intake.stdout)
    ingest_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-ingest-result.schema.json").read_text()
    )
    validate_contract(ingest_schema, intake_result)
    digest = intake_result["sha256"]
    described = subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    result_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-result.schema.json").read_text()
    )
    description = json.loads(described.stdout)
    Draft202012Validator(result_schema).validate(description)
    document = description["documents"][0]
    assert document["identity"]["source_form_id"] == "5000-R"
    source_mention = "line 76" if language == "en" else "ligne 76"
    destination_mention = "line 119" if language == "en" else "ligne 119"
    continuation_mention = "line 77" if language == "en" else "ligne 77"
    reference_link_rule = next(
        rule for rule in document["pdf_rule_candidates"]
        if (source_mention in rule["text"] and destination_mention in rule["text"]
            and continuation_mention in rule["text"])
    )
    references = reference_link_rule["printed_reference_candidates"]
    assert [(item["identifiers"], item["role_candidate"]) for item in references] == [
        (["76"], "source"), (["119"], "destination"), (["77"], "destination"),
    ]
    reference_links = reference_link_rule["field_relation_candidates"]
    assert [
        (item["destination_endpoint_kind"], item["source_reference_index"],
         item["destination_reference_index"], item["destination_identifiers"])
        for item in reference_links
    ] == [("printed_reference", 0, 1, ["119"]),
          ("printed_reference", 0, 2, ["77"])]
    assert [item["relation_index"] for item in reference_links] == [0, 1]
    assert all(item["review_status"] == "review_required"
               and item["resolution_status"] == "unresolved" for item in reference_links)
    expected_directional_links = 2 if language == "en" else 3
    assert intake_coverage_report(database)["pdf_rule_reference_source_destination_links"] == {
        "count": expected_directional_links,
        "by_method": {
            "same_rule_directional_printed_reference_cues_v1": expected_directional_links,
        },
        "by_review_status": {"review_required": expected_directional_links},
        "by_resolution_status": {"unresolved": expected_directional_links},
    }
    source_refs = {
        "first_name": "form1.Page1.Identification.ID_FirstNameInitial",
        "last_name": "form1.Page1.Identification.ID_LastName",
        "province": "form1.Page1.Identification.Prov_DropDown",
    }
    candidates = {
        key: next(field for field in document["field_candidates"]
                  if field["source_ref"] == source_ref)
        for key, source_ref in source_refs.items()
    }
    candidates["employment_income"] = next(
        field for field in document["field_candidates"]
        if field["printed_identifier"] == "10100"
        and field["identifier_kind"] == "line"
        and field["value_type_candidate"] == "decimal"
    )
    candidates["certification_date"] = next(
        field for field in document["field_candidates"]
        if field["source_ref"] == "form1.Page8.Certification.Date"
        and field["value_type_candidate"] == "date"
    )
    assert candidates["first_name"]["localization"]["description_candidate"] == expected_label
    expected_types = {
        "first_name": "text", "last_name": "text", "province": "enum",
        "employment_income": "decimal", "certification_date": "date",
    }
    for key, candidate in candidates.items():
        assert candidate["review_status"] == "review_required"
        assert candidate["localization"]["language"] == language
        assert candidate["value_type_candidate"] == expected_types[key]
        assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"
        assert candidate["widget_candidates"][0]["display_bbox"]
    income = candidates["employment_income"]
    assert income["printed_identifier"] == "10100"
    assert income["identifier_kind"] == "line"
    values = {
        candidates["first_name"]["candidate_id"]: "Codex",
        candidates["last_name"]["candidate_id"]: "Pipeline",
        candidates["province"]["candidate_id"]: "BC" if language == "en" else "1",
        income["candidate_id"]: "1234.56",
        candidates["certification_date"]["candidate_id"]: "2025-04-21",
    }
    if language == "en":
        request = ROOT / "specs/examples/t1-5000-r-generic-fill.en.json"
        example_request = json.loads(request.read_text(encoding="utf-8"))
        assert example_request == {
            "schema_version": "1", "template_sha256": digest, "values": values,
        }
    else:
        request = ROOT / "specs/examples/t1-5000-r-generic-fill.fr.json"
        example_request = json.loads(request.read_text(encoding="utf-8"))
        assert example_request == {
            "schema_version": "1", "template_sha256": digest, "values": values,
        }
    output = tmp_path / f"filled-{language}.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    filled_result = json.loads(filled.stdout)
    Draft202012Validator(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )).validate(filled_result)
    assert {item["candidate_id"]: item["readback_value"]
            for item in filled_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest,
         *(arg for candidate in candidates.values()
           for arg in ("--field", candidate["candidate_id"]))],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    observed = json.loads(readback.stdout)
    Draft202012Validator(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )).validate(observed)
    assert {item["candidate_id"]: item["value"] for item in observed["fields"]} == values
    assert all(item["evidence"][0]["bbox"] for item in observed["fields"])

    # Verify that a filled PDF can be supplied as a fresh input document, with
    # its own hash and candidate catalog rather than the blank template's DB.
    filled_database = tmp_path / f"t1-filled-generic-{language}.sqlite"
    filled_intake = subprocess.run(
        [sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(output),
         "--database", str(filled_database), "--form-id", "5000-R",
         "--language", language],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    filled_intake_result = json.loads(filled_intake.stdout)
    validate_contract(ingest_schema, filled_intake_result)
    fresh_description_process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
         str(filled_database), "--sha256", filled_intake_result["sha256"]],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fresh_description = json.loads(fresh_description_process.stdout)
    Draft202012Validator(result_schema).validate(fresh_description)
    fresh_document = fresh_description["documents"][0]
    fresh_candidates = {
        candidate["source_ref"]: candidate
        for candidate in fresh_document["field_candidates"]
    }
    fresh_ids = [fresh_candidates[candidates[key]["source_ref"]]["candidate_id"]
                 for key in ("first_name", "last_name", "province", "employment_income")]
    fresh_read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(filled_database), "--template-sha256",
         filled_intake_result["sha256"],
         *(arg for candidate_id in fresh_ids for arg in ("--field", candidate_id))],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fresh_read_result = json.loads(fresh_read.stdout)
    Draft202012Validator(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )).validate(fresh_read_result)
    assert [field["value"] for field in fresh_read_result["fields"]] == [
        "Codex", "Pipeline", values[candidates["province"]["candidate_id"]], "1234.56",
    ]

    province = next(item for item in observed["fields"]
                    if item["candidate_id"] == candidates["province"]["candidate_id"])
    assert province["binding_status_candidate"] == "choice_list_candidate"
    expected_province = values[candidates["province"]["candidate_id"]]
    assert (expected_province, "BC") in [(option["value"], option["label"])
                                          for option in province["state_options"]]
    native = (PdfReader(output, strict=True).get_fields() or {})[
        candidates["province"]["native_pdf_field_candidates"][0]
    ]
    assert str(native["/V"]) == values[candidates["province"]["candidate_id"]]
    checkbox = next(
        field for field in document["field_candidates"]
        if field["source_ref"].startswith("form1.Page1.Info_Spouse_CLP.")
        and field["value_type_candidate"] == "boolean"
    )
    checkbox_read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest,
         "--field", checkbox["candidate_id"]],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    checkbox_result = json.loads(checkbox_read.stdout)
    assert checkbox_result["status"] == "partial"
    assert checkbox_result["fields"][0]["value_status"] == "unsupported"
    checkbox_request = tmp_path / f"unsupported-checkbox-{language}.json"
    checkbox_request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest,
        "values": {checkbox["candidate_id"]: "1"},
    }), encoding="utf-8")
    checkbox_output = tmp_path / f"unsupported-checkbox-{language}.pdf"
    checkbox_rejected = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(checkbox_request),
         "--output", str(checkbox_output)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert checkbox_rejected.returncode != 0
    assert not checkbox_output.exists()
    invalid_request = tmp_path / f"invalid-province-{language}.json"
    invalid_request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest,
        "values": {candidates["province"]["candidate_id"]: "NOT-A-CRA-OPTION"},
    }), encoding="utf-8")
    invalid_output = tmp_path / f"must-not-exist-{language}.pdf"
    rejected = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(invalid_request),
         "--output", str(invalid_output)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert rejected.returncode != 0
    assert not invalid_output.exists()
    with sqlite3.connect(database) as db:
        db.execute(
            "UPDATE intake_documents SET source_path=? WHERE sha256=?",
            (str(ROOT / "data/sources/t2/t2-fill-26e.pdf"), digest),
        )
    with pytest.raises(ValueError, match="stored original PDF no longer matches its intake hash"):
        read_intake_xfa_fields(
            pdf, database, digest, [candidates["province"]["candidate_id"]],
        )


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule49_intake_fill_readback(
    tmp_path, monkeypatch, language, capsys,
):
    """CRA index ID discovery feeds generic schedule extraction and roundtrip."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    source_dir = ROOT / f"data/sources/t2-indexed/T2SCH49/{language}"
    manifest_path = next(source_dir.glob("*.manifest.json"))
    pdf = Path(str(manifest_path).replace(".manifest.json", ".pdf"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch49-generic-{language}.sqlite"
    manifests = {
        lang: json.loads(
            (ROOT / f"data/sources/t2-indexed/T2SCH49/{lang}/T2SCH49-CRA-t2sch49-fill-26.manifest.json")
            .read_text(encoding="utf-8")
        )
        for lang in ("en", "fr")
    }

    def cache_fixture(source_path: Path, directory: Path, suffix: str, digest: str):
        assert hashlib.sha256(source_path.read_bytes()).hexdigest() == digest
        destination = directory / f"{digest}{suffix}"
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(source_path.read_bytes())
        return destination, digest

    def fetch_html(url, directory, **_kwargs):
        lang = "fr" if "/fr/" in url else "en"
        source = manifests[lang]["localization_sources"][0]
        return cache_fixture(
            ROOT / source["artifact_path"], Path(directory), ".html", source["source_sha256"],
        )

    def fetch_pdf(url, directory, **_kwargs):
        lang = next(lang for lang, source in manifests.items() if source["source_url"] == url)
        source = manifests[lang]
        fixture = ROOT / f"data/sources/t2-indexed/T2SCH49/{lang}/T2SCH49-CRA-t2sch49-fill-26.pdf"
        return cache_fixture(fixture, Path(directory), ".pdf", source["sha256"])

    monkeypatch.setattr(harvest_module, "fetch_html", fetch_html)
    monkeypatch.setattr(harvest_module, "fetch_pdf", fetch_pdf)
    index_inventory = ROOT / "specs/evidence/discovery-cra-form-index.json"
    monkeypatch.setattr(sys, "argv", [
        "cra-forms", "harvest-cra-index", "--index-inventory", str(index_inventory),
        "--database", str(database), "--artifact-dir", str(tmp_path / "index-artifacts"),
        "--form-id", "T2SCH49",
    ])
    cli.main()
    harvest = json.loads(capsys.readouterr().out)
    assert harvest["requested"] == 2
    assert harvest["status_counts"] == {"intake_complete": 2}
    harvested_by_language = {row["language"]: row for row in harvest["results"]}
    assert set(harvested_by_language) == {"en", "fr"}
    assert {lang: row["pdf_url"] for lang, row in harvested_by_language.items()} == {
        lang: source["source_url"] for lang, source in manifests.items()
    }
    intake_result = next(row["intake"] for row in harvest["results"]
                         if row["language"] == language)
    digest = intake_result["sha256"]
    assert digest == manifest["sha256"]
    validate_contract(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-ingest-result.schema.json").read_text()
    ), intake_result)

    described = subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
         str(database), "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    description = json.loads(described.stdout)
    validate_contract(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-result.schema.json").read_text()
    ), description)
    document = description["documents"][0]
    assert document["identity"]["source_form_id"] == "T2SCH49"
    assert len(document["field_candidates"]) >= 24
    assert all(field["review_status"] == "review_required"
               and field["localization"]["language"] == language
               and field["localization"]["description_candidate"]
               for field in document["field_candidates"])
    assert sum(bool(field["widget_candidates"]
                    and field["widget_candidates"][0]["display_bbox"])
               for field in document["field_candidates"]) >= 24
    column_rules = [
        rule for rule in document["pdf_rule_candidates"]
        if rule["text"].casefold().startswith(("column ", "colonne "))
    ]
    assert len(column_rules) == 4
    assert {rule["text"].split(":", 1)[0].split()[-1] for rule in column_rules} == {
        "1", "2", "3", "4",
    }
    assert all(rule["language"] == language
               and rule["review_status"] == "review_required"
               and rule["logic_status"] == "text_only"
               and rule["bbox"] and rule["source_spans"]
               for rule in column_rules)
    wrapped_rule = next(rule for rule in column_rules if rule["text"].startswith(
        "Column 1:" if language == "en" else "Colonne 1"
    ))
    assert len(wrapped_rule["source_spans"]) >= 3
    assert (
        "deemed not to be associated" in wrapped_rule["text"]
        if language == "en"
        else "réputées ne pas être associées" in wrapped_rule["text"]
    )
    candidate = next(
        field for field in document["field_candidates"]
        if field["printed_identifier"] == "100"
        and field.get("occurrence", 0) == 0
        and field["value_type_candidate"] == "text"
        and "row1" in field["source_ref"].casefold()
    )
    row2_candidate = next(
        field for field in document["field_candidates"]
        if field["printed_identifier"] == "100"
        and field["value_type_candidate"] == "text"
        and "row2" in field["source_ref"].casefold()
    )
    amount_candidate = next(
        field for field in document["field_candidates"]
        if field["printed_identifier"] == "400"
        and field["value_type_candidate"] == "decimal"
        and "row1" in field["source_ref"].casefold()
    )
    candidates = [candidate, row2_candidate, amount_candidate]
    assert [field["value_type_candidate"] for field in candidates] == ["text", "text", "decimal"]
    assert all(field["review_status"] == "review_required"
               and field["localization"]["language"] == language
               and field["localization"]["description_candidate"]
               and field["pdf_binding_status"] == "unique_widget_path_candidate"
               and field["widget_candidates"][0]["display_bbox"]
               for field in candidates)

    selected = [field["candidate_id"] for field in candidates]
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest,
         *(arg for field_id in selected for arg in ("--field", field_id))],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    ), blank_result)
    blank_by_id = {field["candidate_id"]: field for field in blank_result["fields"]}
    assert all(field["value_status"] == "blank" and field["evidence"][0]["bbox"]
               for field in blank_by_id.values())

    values = {
        selected[0]: "Example Associated Corporation",
        selected[1]: "Second Associated Corporation",
        selected[2]: "1234.56",
    }
    request_path = ROOT / f"specs/examples/t2sch49-generic-fill.{language}.json"
    request = json.loads(request_path.read_text(encoding="utf-8"))
    assert request == {"schema_version": "1", "template_sha256": digest, "values": values}
    output_pdf = tmp_path / f"T2SCH49-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(request_path),
         "--output", str(output_pdf)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    ), fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values

    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output_pdf),
         "--database", str(database), "--template-sha256", digest,
         *(arg for field_id in selected for arg in ("--field", field_id))],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    ), read_result)
    readback_by_id = {field["candidate_id"]: field for field in read_result["fields"]}
    assert {field_id: field["value"] for field_id, field in readback_by_id.items()} == values
    assert all(field["evidence"][0]["bbox"] for field in readback_by_id.values())


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule524_corporation_identity_roundtrip(
    tmp_path, monkeypatch, language, capsys,
):
    """A CRA form ID drives a small bilingual T2 form into generic roundtrips."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH524",
    )
    intake_result = by_language[language]["intake"]
    manifest = manifests[language]
    pdf = pdfs[language]
    digest = intake_result["sha256"]
    assert digest == manifest["sha256"]
    assert intake_result["xfa_field_count"] == 26
    validate_contract(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-ingest-result.schema.json").read_text()
    ), intake_result)

    described = subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
         str(database), "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    description = json.loads(described.stdout)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH524"
    assert description["identity"]["source_language"] == language
    assert description["identity"]["source_title"] == manifest["title"].split(" ", 1)[1]
    landing = description["landing_evidence"][0]
    assert landing["language"] == language
    assert landing["purpose_candidate"] == manifest["purpose"]
    candidates = {}
    for candidate in description["field_candidates"]:
        widgets = candidate.get("widget_candidates") or []
        if not widgets:
            continue
        widget_name = widgets[0]["field_name"]
        if widget_name.endswith("NameOfCorp_TextField[0]"):
            candidates["corporation_name"] = candidate
        elif widget_name.endswith("BusinessNumber[0]"):
            candidates["business_number"] = candidate
    assert set(candidates) == {"corporation_name", "business_number"}
    checkbox_candidates = [
        candidate for candidate in description["field_candidates"]
        if candidate.get("widget_candidates")
        and "TypesBox_1[" in candidate["widget_candidates"][0]["field_name"]
    ]
    assert len(checkbox_candidates) == 21
    assert len({candidate["printed_option_identifier_candidate"]
                for candidate in checkbox_candidates}) == 21
    assert all(
        candidate["localization"]["language"] == language
        and candidate["localization"]["description_candidate"]
        and candidate["widget_candidates"][0]["field_type"] == "CheckBox"
        and candidate["widget_candidates"][0]["display_bbox"]
        for candidate in checkbox_candidates
    )
    tri_state = next(
        candidate for candidate in checkbox_candidates
        if candidate["printed_option_identifier_candidate"] == "01"
    )
    assert tri_state["value_type_candidate"] == "enum"
    assert tri_state["value_type_method"] == "xfa_checkbutton_state_cardinality_v1"
    assert sum(candidate["value_type_candidate"] == "boolean"
               for candidate in checkbox_candidates) == 20
    assert all(
        candidate["review_status"] == "review_required"
        and candidate["localization"]["language"] == language
        and candidate["localization"]["description_candidate"]
        and candidate["widget_candidates"][0]["display_bbox"]
        for candidate in candidates.values()
    )
    values = {
        candidates["corporation_name"]["candidate_id"]: "Example Corporation",
        candidates["business_number"]["candidate_id"]: "123456789RT0001",
    }
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest,
         *(arg for candidate_id in values for arg in ("--field", candidate_id))],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    ), blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])

    request = tmp_path / f"t2sch524-{language}-fill.json"
    request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest, "values": values,
    }), encoding="utf-8")
    output = tmp_path / f"t2sch524-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    ), fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values

    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest,
         *(arg for candidate_id in values for arg in ("--field", candidate_id))],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    ), read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])

    checkbox_read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest,
         *(arg for candidate in checkbox_candidates
           for arg in ("--field", candidate["candidate_id"]))],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    checkbox_result = json.loads(checkbox_read.stdout)
    validate_contract(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    ), checkbox_result)
    assert checkbox_result["status"] == "partial"
    assert len(checkbox_result["fields"]) == 21
    checkbox_by_option = {
        field["printed_option_identifier_candidate"]: field
        for field in checkbox_result["fields"]
    }
    assert len(checkbox_by_option) == 21
    assert checkbox_by_option["01"]["value_status"] == "unsupported"
    assert checkbox_by_option["01"]["binding_status_candidate"] == "duplicate_candidate"
    for option, field in checkbox_by_option.items():
        assert field["binding_status_candidate"] == "duplicate_candidate"
        assert field["evidence"][0]["bbox"]
        if option == "01":
            continue
        assert field["value_status"] == "present"
        assert field["value"] == "0"
        assert field["value_source_method"] == "native_xfa_checkbox_appearance_v1"
        assert len(field["state_options"]) == 2

    checked_pdf = tmp_path / f"t2sch524-{language}-checked-widget.pdf"
    checked_doc = pymupdf.open(pdf)
    target_field = None
    for page in checked_doc:
        for widget in page.widgets() or []:
            if widget.field_name.endswith("TypesBox_1[1]"):
                widget.field_value = True
                widget.update()
                target_field = widget
                break
        if target_field is not None:
            break
    assert target_field is not None
    checked_doc.save(checked_pdf)
    checked_doc.close()
    checked = read_intake_xfa_fields(
        checked_pdf, database, digest,
        [checkbox_by_option["02"]["candidate_id"]],
    )
    assert checked["fields"][0]["value"] == "2"
    assert checked["fields"][0]["value_status"] == "present"
    assert checked["fields"][0]["value_source_method"] == "native_xfa_checkbox_appearance_v1"

    checkbox_request = tmp_path / f"t2sch524-{language}-checkbox-fill.json"
    checkbox_request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest,
        "values": {checkbox_by_option["02"]["candidate_id"]: "2"},
    }), encoding="utf-8")
    checkbox_output = tmp_path / f"t2sch524-{language}-checkbox-filled.pdf"
    rejected = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(checkbox_request),
         "--output", str(checkbox_output)],
        cwd=ROOT, capture_output=True, text=False, check=False,
    )
    assert rejected.returncode != 0
    assert not checkbox_output.exists()

    # A shared global checkbox path is writable only when its requested state
    # identifies one option and every native checkbox can be synchronized.
    option_03 = checkbox_by_option["03"]["candidate_id"]
    group_request = tmp_path / f"t2sch524-{language}-group-fill.json"
    group_request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest,
        "values": {option_03: "3"},
    }), encoding="utf-8")
    group_output = tmp_path / f"t2sch524-{language}-group-filled.pdf"
    group_fill = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(group_request), "--output", str(group_output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    group_result = json.loads(group_fill.stdout)
    validate_contract(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    ), group_result)
    assert group_result["written"][0]["readback_value"] == "3"
    dataset_values, dataset_errors = generic_runtime_module.read_xfa_values_with_errors(
        group_output, ["form1.TypesBox_1"],
    )
    assert not dataset_errors
    assert dataset_values["form1.TypesBox_1"] == "3"
    group_native = PdfReader(group_output, strict=True).get_fields() or {}
    for option, field in checkbox_by_option.items():
        native_name = field["native_pdf_field_candidates"][0]
        expected_state = "/3" if option == "03" else "/Off"
        assert str(group_native[native_name]["/V"]) == expected_state
        assert str(group_native[native_name].indirect_reference.get_object()["/AS"]) == expected_state
    automatic_group_read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(group_output),
         "--database", str(database), "--field", option_03],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    automatic_group_result = json.loads(automatic_group_read.stdout)
    validate_contract(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    ), automatic_group_result)
    assert automatic_group_result["document"]["template_sha256"] == digest
    assert automatic_group_result["fields"][0]["value"] == "3"

    # Exercise the group mapping away from the first supported option and
    # verify that a default raw state clears every native widget.
    for selected_option, raw_value in (("12", None), ("21", None), ("03", "0")):
        selected_id = checkbox_by_option[selected_option]["candidate_id"]
        if raw_value is None:
            raw_value = next(
                state["value"] for state in checkbox_by_option[selected_option]["state_options"]
                if state["value"] != "0"
            )
        selected_output = tmp_path / f"t2sch524-{language}-option-{selected_option}-{raw_value}.pdf"
        selected_result = generic_runtime_module.fill_intake_xfa_fields(
            pdf, database, digest, {selected_id: raw_value}, selected_output,
        )
        assert selected_result["written"][0]["readback_value"] == raw_value
        selected_native = PdfReader(selected_output, strict=True).get_fields() or {}
        for option, field in checkbox_by_option.items():
            native_name = field["native_pdf_field_candidates"][0]
            selected_export = next(
                (state.get("pdf_option_export") for state in field["state_options"]
                 if state["value"] == raw_value), None,
            )
            expected_state = (
                selected_export if raw_value != "0" and option == selected_option else "/Off"
            )
            assert str(selected_native[native_name]["/V"]) == expected_state

    # The raw state 2 is declared by both options 01 and 02, so it remains
    # rejected rather than selecting two native checkboxes by accident.
    ambiguous_output = tmp_path / f"t2sch524-{language}-ambiguous-group.pdf"
    with pytest.raises(ValueError, match="ambiguous"):
        generic_runtime_module.fill_intake_xfa_fields(
            pdf, database, digest, {checkbox_by_option["02"]["candidate_id"]: "2"},
            ambiguous_output,
        )
    assert not ambiguous_output.exists()
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_l400_generic_intake_fill_readback(tmp_path, monkeypatch, language, capsys):
    """The CRA index selection, generic intake, and I/O work without a semantic manifest."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    source = json.loads((ROOT / "data/sources/l400/2023/source.json").read_text())
    localized = source["languages"][language]
    pdf = ROOT / localized["pdf_path"]
    digest = localized["pdf_sha256"]
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == digest
    database = tmp_path / f"l400-{language}.sqlite"
    artifact_dir = tmp_path / "artifacts"

    def cache_fixture(source_path, directory, suffix, expected_digest):
        assert hashlib.sha256(source_path.read_bytes()).hexdigest() == expected_digest
        cached = Path(directory) / f"{expected_digest}{suffix}"
        cached.parent.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(source_path.read_bytes())
        return cached, expected_digest

    def fetch_landing(url, directory, **_kwargs):
        lang = "fr" if "/fr/" in url else "en"
        item = source["languages"][lang]
        return cache_fixture(
            ROOT / item["landing_snapshot_path"], Path(directory), ".html",
            item["landing_sha256"],
        )

    def fetch_source_pdf(url, directory, **_kwargs):
        lang = "fr" if url.endswith("23f.pdf") else "en"
        item = source["languages"][lang]
        assert url == item["pdf_url"]
        return cache_fixture(pdf if lang == language else ROOT / source["languages"][lang]["pdf_path"],
                             Path(directory), ".pdf", item["pdf_sha256"])

    monkeypatch.setattr(harvest_module, "fetch_html", fetch_landing)
    monkeypatch.setattr(harvest_module, "fetch_pdf", fetch_source_pdf)
    inventory_path = ROOT / "specs/evidence/discovery-cra-form-index.json"
    monkeypatch.setattr(sys, "argv", [
        "cra-forms", "harvest-cra-index", "--index-inventory", str(inventory_path),
        "--database", str(database), "--artifact-dir", str(artifact_dir),
        "--form-id", "L400", "--workers", "2", "--include-static-layout",
        "--select-pdf", f"L400:en={source['languages']['en']['pdf_url']}",
        "--select-pdf", f"L400:fr={source['languages']['fr']['pdf_url']}",
    ])
    cli.main()
    harvest_result = json.loads(capsys.readouterr().out)
    assert harvest_result["status_counts"] == {"intake_complete": 2}
    assert harvest_result["coverage"]["pending_refresh"] == 0
    by_language = {row["language"]: row for row in harvest_result["results"]}
    intake_result = by_language[language]["intake"]
    assert intake_result["sha256"] == digest
    assert intake_result["intake_status"] == "review_required"
    assert intake_result["static_layout"]["extractor_version"] == STATIC_LAYOUT_EXTRACTOR_VERSION
    assert by_language[language]["pdf_selection_method"] == "explicit_source_selection"
    assert by_language[language]["landing_page_purpose_candidate"] == localized["purpose_candidate"]

    described = subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    description = json.loads(described.stdout)["documents"][0]
    assert description["identity"]["source_form_id"] == "L400"
    assert description["identity"]["source_language"] == language
    candidate = next(
        item for item in description["field_candidates"]
        if item["candidate_id"] == localized["candidate_id"]
    )
    assert candidate["localization"]["description_candidate"] == localized["candidate_description"]
    assert candidate["value_type_candidate"] == "text"
    assert candidate["review_status"] == "review_required"
    assert candidate["widget_candidates"][0]["display_bbox"]

    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest,
         "--field", localized["candidate_id"]],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    validate_contract(runtime_schema, blank_result)
    assert blank_result["fields"][0]["value_status"] == "blank"
    assert blank_result["fields"][0]["evidence"][0]["bbox"]

    request_path = ROOT / f"specs/examples/l400-generic-fill.{language}.json"
    request = json.loads(request_path.read_text())
    output = tmp_path / f"l400-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(request_path), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert fill_result["status"] == "complete"
    assert fill_result["semantic_mapping_status"] == "review_required"
    assert fill_result["tax_validation_status"] == "not_implemented"
    assert fill_result["written"][0]["readback_value"] == request["values"][localized["candidate_id"]]

    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest,
         "--field", localized["candidate_id"]],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    result = json.loads(readback.stdout)
    validate_contract(runtime_schema, result)
    assert result["fields"][0]["value"] == request["values"][localized["candidate_id"]]
    assert result["fields"][0]["description_candidate"] == localized["candidate_description"]
    assert result["fields"][0]["evidence"][0]["bbox"]
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule308_unseen_form_roundtrip(
    tmp_path, monkeypatch, language, capsys,
):
    """An uncurated T2 schedule still supports localized generic PDF I/O."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH308",
    )
    manifest = manifests[language]
    pdf = pdfs[language]
    intake = by_language[language]["intake"]
    digest = intake["sha256"]
    assert intake["source_form_id"] == "T2SCH308"
    assert intake["xfa_field_count"] == 46
    validate_contract(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-ingest-result.schema.json").read_text()
    ), intake)

    described = subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
         str(database), "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    description = json.loads(described.stdout)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH308"
    assert description["identity"]["source_language"] == language
    assert len(description["field_candidates"]) == 46
    corporation_name = next(
        candidate for candidate in description["field_candidates"]
        if candidate["candidate_id"] == "xfa:00007"
    )
    expected_description = {
        "en": "Corporation's name", "fr": "Nom de la société",
    }[language]
    assert corporation_name["value_type_candidate"] == "text"
    assert corporation_name["localization"]["language"] == language
    assert corporation_name["localization"]["description_candidate"] == expected_description
    assert corporation_name["review_status"] == "review_required"
    assert corporation_name["pdf_binding_status"] == "unique_widget_path_candidate"
    assert corporation_name["widget_candidates"][0]["display_bbox"] == [22.0, 96.0, 338.0, 107.0]

    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest,
         "--field", corporation_name["candidate_id"]],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert blank_result["fields"][0]["value_status"] == "blank"
    assert blank_result["fields"][0]["evidence"][0]["bbox"]

    value = "Pipeline Test Corporation"
    request = tmp_path / f"t2sch308-{language}-fill.json"
    request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest,
        "values": {corporation_name["candidate_id"]: value},
    }), encoding="utf-8")
    output = tmp_path / f"t2sch308-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert fill_result["written"][0]["readback_value"] == value

    # A new hash and empty catalog must be enough to recover the filled value.
    fresh_database = tmp_path / f"t2sch308-{language}-fresh.sqlite"
    fresh_intake = subprocess.run(
        [sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(output),
         "--database", str(fresh_database), "--form-id", "T2SCH308", "--language", language],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fresh_result = json.loads(fresh_intake.stdout)
    validate_contract(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-ingest-result.schema.json").read_text()
    ), fresh_result)
    assert fresh_result["sha256"] != digest
    fresh_read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(fresh_database), "--template-sha256", fresh_result["sha256"],
         "--field", corporation_name["candidate_id"]],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fresh_read_result = json.loads(fresh_read.stdout)
    validate_contract(runtime_schema, fresh_read_result)
    assert fresh_read_result["fields"][0]["value"] == value
    with sqlite3.connect(fresh_database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_indexed_bilingual_xfa_pairing_is_persisted_and_idempotent(
    tmp_path, monkeypatch, capsys,
):
    """The index-driven XFA pairing CLI records review-only localized candidates."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, _manifests, _pdfs, _by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH308",
    )
    pair_schema = json.loads(
        (ROOT / "cra_forms/schemas/bilingual-xfa-index-pairs.schema.json").read_text()
    )
    command = [
        sys.executable, "-m", "cra_forms", "suggest-bilingual-xfa-index-pairs",
        "--database", str(database), "--form-id", "T2SCH308",
    ]
    first = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=True)
    result = json.loads(first.stdout)
    validate_contract(pair_schema, result)
    assert result["form_count"] == 1
    assert result["persisted_form_count"] == 1
    assert result["persisted_pair_count"] == 50
    form = result["forms"][0]
    assert form["status"] == "pair_report_persisted"
    assert form["pairing_status_counts"]["unique_xfa_path_match_requires_review"] == 38

    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT count(*) FROM intake_bilingual_xfa_pair_runs WHERE form_id='T2SCH308'",
        ).fetchone()[0] == 1
        assert db.execute(
            "SELECT count(*) FROM intake_bilingual_xfa_pairs WHERE pair_run_id=? "
            "AND review_status='review_required' AND semantic_equivalence_asserted=0",
            (form["pair_run_id"],),
        ).fetchone()[0] == 50

    second = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=True)
    repeated = json.loads(second.stdout)
    validate_contract(pair_schema, repeated)
    assert repeated["forms"][0]["status"] == "already_current"
    assert repeated["forms"][0]["pair_run_id"] == form["pair_run_id"]
    assert repeated["forms"][0]["pair_count"] == 50
    assert repeated["forms"][0]["pairing_status_counts"] == {
        status: count for status, count in form["pairing_status_counts"].items() if count
    }
    assert repeated["persisted_form_count"] == 0
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT count(*) FROM intake_bilingual_xfa_pair_runs WHERE form_id='T2SCH308'",
        ).fetchone()[0] == 1

    coverage = subprocess.run(
        [sys.executable, "-m", "cra_forms", "report-intake", "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    coverage_result = json.loads(coverage.stdout)
    coverage_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-coverage-report.schema.json").read_text()
    )
    validate_contract(coverage_schema, coverage_result)
    assert coverage_result["bilingual_xfa_pairs"] == {
        "pair_run_count": 1, "form_count": 1, "pair_record_count": 50,
        "by_pairing_status": {
            status: count for status, count in form["pairing_status_counts"].items() if count
        },
        "by_review_status": {"review_required": 50},
        "semantic_equivalence_asserted_count": 0,
    }


def test_indexed_bilingual_xfa_pairing_reports_shared_pdf_without_pairing(
    tmp_path, monkeypatch, capsys,
):
    """A single shared artifact indexed for both languages is not paired to itself."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, _manifests, _pdfs, _by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH308",
    )
    with sqlite3.connect(database) as db:
        english_hash = db.execute(
            "SELECT artifact_sha256 FROM intake_discoveries "
            "WHERE form_id='T2SCH308' AND language='en'",
        ).fetchone()[0]
        db.execute(
            "UPDATE intake_discoveries SET artifact_sha256=? "
            "WHERE form_id='T2SCH308' AND language='fr'", (english_hash,),
        )
    result = subprocess.run(
        [sys.executable, "-m", "cra_forms", "suggest-bilingual-xfa-index-pairs",
         "--database", str(database), "--form-id", "T2SCH308"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    report = json.loads(result.stdout)
    validate_contract(json.loads(
        (ROOT / "cra_forms/schemas/bilingual-xfa-index-pairs.schema.json").read_text()
    ), report)
    assert report["forms"][0]["status"] == "shared_pdf_across_languages"
    assert report["forms"][0]["english_sha256"] == report["forms"][0]["french_sha256"]
    assert report["persisted_form_count"] == 0
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT count(*) FROM intake_bilingual_xfa_pair_runs").fetchone()[0] == 0


def test_indexed_bilingual_xfa_mapping_draft_runs_intake_to_persisted_proposals(
    tmp_path, monkeypatch, capsys,
):
    """One indexed CRA form flows through pairing into source-pinned DB drafts."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, _pdfs, _by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH308",
    )
    edition_map = tmp_path / "edition-map.json"
    edition_map.write_text(json.dumps({
        "T2SCH308": manifests["en"]["edition"],
    }), encoding="utf-8")
    output_dir = tmp_path / "mapping-drafts"
    summary_path = tmp_path / "mapping-batch.json"
    completed = subprocess.run(
        [sys.executable, "-m", "cra_forms", "draft-bilingual-xfa-index-mappings",
         "--database", str(database), "--form-id", "T2SCH308",
         "--edition-map", str(edition_map), "--output-dir", str(output_dir),
         "--output", str(summary_path)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    summary = json.loads(completed.stdout)
    schema = json.loads(
        (ROOT / "cra_forms/schemas/bilingual-xfa-index-mappings.schema.json").read_text()
    )
    validate_contract(schema, summary)
    assert json.loads(summary_path.read_text()) == summary
    assert summary["status_counts"] == {"draft_persisted": 1}
    assert summary["persisted_draft_count"] == 1
    form = summary["forms"][0]
    assert form["status"] == "draft_persisted"
    assert form["edition_id"] == manifests["en"]["edition"]
    assert form["proposal_candidate_count"] > 0
    assert form["localized_candidate_count"] == form["proposal_candidate_count"] * 2
    draft_path = Path(form["draft_path"])
    assert draft_path == output_dir / "T2SCH308.draft.json"
    draft = json.loads(draft_path.read_text())
    draft_schema = json.loads(
        (ROOT / "cra_forms/schemas/bilingual-xfa-mapping-draft.schema.json").read_text()
    )
    validate_contract(draft_schema, draft)
    assert draft["source_hashes"] == {
        language: manifests[language]["sha256"] for language in ("en", "fr")
    }
    assert draft["semantic_mapping_created"] is False
    assert draft["applicable_to_ingest"] is False
    assert all(item["review_status"] == "review_required"
               for item in draft["mapping_candidates"])
    with sqlite3.connect(database) as db:
        stored = db.execute(
            "SELECT proposal_set_id,review_required,semantic_mapping_created,applicable_to_ingest "
            "FROM intake_semantic_proposal_sets WHERE proposal_set_id=?",
            (form["proposal_set_id"],),
        ).fetchone()
        assert stored == (form["proposal_set_id"], 1, 0, 0)
        assert db.execute(
            "SELECT count(*) FROM intake_semantic_proposals WHERE proposal_set_id=?",
            (form["proposal_set_id"],),
        ).fetchone()[0] == form["proposal_candidate_count"]
        assert db.execute(
            "SELECT count(*) FROM intake_semantic_proposal_localizations "
            "WHERE proposal_set_id=? AND review_status='review_required'",
            (form["proposal_set_id"],),
        ).fetchone()[0] == form["localized_candidate_count"]
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule525_form_id_intake_fill_readback(
    tmp_path, monkeypatch, language, capsys,
):
    """A second CRA T2 schedule supports generic identity and amount roundtrips."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH525",
    )
    manifest = manifests[language]
    pdf = pdfs[language]
    intake = by_language[language]["intake"]
    digest = intake["sha256"]
    assert digest == manifest["sha256"]
    assert intake["xfa_field_count"] == 26
    validate_contract(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-ingest-result.schema.json").read_text()
    ), intake)

    described = subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
         str(database), "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    document = json.loads(described.stdout)["documents"][0]
    assert document["identity"]["source_form_id"] == "T2SCH525"
    assert document["identity"]["source_language"] == language
    assert document["identity"]["source_title"] == manifest["title"].split(" ", 1)[1]
    purpose_source = next(
        source for source in manifest["localization_sources"]
        if source["metadata_key"] == "purpose"
    )
    assert purpose_source["source_text"] == manifest["purpose"]
    assert purpose_source["source_sha256"] == digest
    assert purpose_source["extraction_method"] == "pdf-first-page-purpose-bullet-v1"
    purpose_evidence = document["landing_evidence"][0]
    purpose_source_candidate = document["purpose_evidence_candidates"][0]
    assert purpose_source_candidate["source_role"] == "form_pdf"
    assert purpose_source_candidate["source_url"] == purpose_source["source_url"]
    assert purpose_source_candidate["source_sha256"] == digest
    assert manifest["purpose_status"] == "source_text_candidate"
    assert purpose_evidence["purpose_candidate"]
    assert purpose_evidence["purpose_method"] == "pdf-first-page-purpose-bullet-v1"
    assert purpose_evidence["evidence_method"] == "pdf-first-page-purpose-bullet-v1"
    assert purpose_evidence["artifact_sha256"] == digest
    if language == "en":
        assert purpose_evidence["purpose_candidate"].startswith("Use this schedule if you are a corporation")
        assert "calculate an Ontario political contributions tax credit" in purpose_evidence["purpose_candidate"]
    else:
        assert purpose_evidence["purpose_candidate"].startswith("Utilisez cette annexe si vous êtes une société")
        assert "calculer un crédit d'impôt de l'Ontario pour contributions politiques" in purpose_evidence["purpose_candidate"]

    # Force a landing-evidence refresh to prove the PDF-derived purpose can be
    # reconstructed from the pinned intake text during offline replay.
    with sqlite3.connect(database) as db:
        db.execute(
            "UPDATE intake_discoveries SET landing_evidence_version=NULL "
            "WHERE form_id='T2SCH525'"
        )

    def unexpected_network(*_args, **_kwargs):
        pytest.fail("offline form-ID replay must use only pinned source artifacts")

    monkeypatch.setattr(harvest_module, "fetch_html", unexpected_network)
    monkeypatch.setattr(harvest_module, "fetch_pdf", unexpected_network)
    monkeypatch.setattr(sys, "argv", [
        "cra-forms", "harvest-cra-index", "--index-inventory",
        str(ROOT / "specs/evidence/discovery-cra-form-index.json"),
        "--database", str(database), "--artifact-dir", str(tmp_path / "artifacts"),
        "--form-id", "T2SCH525", "--offline",
    ])
    cli.main()
    offline_replay = json.loads(capsys.readouterr().out)
    assert offline_replay["status_counts"] == {"intake_complete": 2}
    with sqlite3.connect(database) as db:
        stored_purpose = db.execute(
            "SELECT landing_page_purpose_candidate,landing_page_purpose_method "
            "FROM intake_discoveries WHERE form_id='T2SCH525' AND language=?",
            (language,),
        ).fetchone()
        assert stored_purpose == (
            purpose_evidence["purpose_candidate"], "pdf-first-page-purpose-bullet-v1",
        )
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []

    candidates = {}
    for candidate in document["field_candidates"]:
        widgets = candidate.get("widget_candidates") or []
        if not widgets:
            continue
        widget_name = widgets[0]["field_name"]
        if widget_name.endswith("Corp_Name[0]"):
            candidates["corporation_name"] = candidate
        elif widget_name.endswith("BusinessNumber[0]"):
            candidates["business_number"] = candidate
        elif (candidate["value_type_candidate"] == "decimal"
              and candidate["printed_identifier"] == "190"
              and candidate["occurrence_candidate"] == 0):
            candidates["eligible_contribution_balance"] = candidate
    assert set(candidates) == {
        "corporation_name", "business_number", "eligible_contribution_balance",
    }
    expected_types = {"corporation_name": "text", "business_number": "identifier",
                      "eligible_contribution_balance": "decimal"}
    assert all(
        candidate["value_type_candidate"] == expected_types[name]
        and candidate["review_status"] == "review_required"
        and candidate["localization"]["language"] == language
        and candidate["localization"]["description_candidate"]
        and candidate["widget_candidates"][0]["display_bbox"]
        for name, candidate in candidates.items()
    )
    values = {
        candidates["corporation_name"]["candidate_id"]: "Example Corporation",
        candidates["business_number"]["candidate_id"]: "123456789RT0001",
        candidates["eligible_contribution_balance"]["candidate_id"]: "1234.56",
    }
    field_args = [arg for candidate_id in values for arg in ("--field", candidate_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" and field["evidence"][0]["bbox"]
               for field in blank_result["fields"])

    request = tmp_path / f"t2sch525-{language}-fill.json"
    request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest, "values": values,
    }), encoding="utf-8")
    output = tmp_path / f"t2sch525-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    observed_values = {field["candidate_id"]: field["value"] for field in read_result["fields"]}
    assert {candidate_id: observed_values[candidate_id] for candidate_id in values} == values
    assert all(value is None for candidate_id, value in observed_values.items()
               if candidate_id not in values)
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule101_field_code_and_amount_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """A GIFI field-code column remains an identifier through generic PDF I/O."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH101",
    )
    manifest = manifests[language]
    pdf = pdfs[language]
    digest = manifest["sha256"]
    assert by_language[language]["intake"]["sha256"] == digest
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH101"
    assert description["identity"]["source_language"] == language
    assert description["identity"]["source_title"] == manifest["title"].split(" ", 1)[1]
    assert description["landing_evidence"][0]["purpose_candidate"] == manifest["purpose"]

    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    assert set(candidates) == {f"xfa:{index:05d}" for index in range(230)}
    assert {
        value_type: sum(field["value_type_candidate"] == value_type
                        for field in candidates.values())
        for value_type in ("text", "identifier", "decimal", "date", "unknown")
    } == {"text": 2, "identifier": 107, "decimal": 115, "date": 1, "unknown": 5}
    xfa_readonly_ids = {
        field["candidate_id"] for field in description["xfa_fields"]
        if field["access"] == "readOnly"
    }
    readonly_ids = {
        candidate_id for candidate_id, field in candidates.items()
        if field["access_candidate"] == "readOnly"
    }
    assert readonly_ids == xfa_readonly_ids
    assert readonly_ids == {"xfa:00196", "xfa:00226", "xfa:00227", "xfa:00228", "xfa:00229"}
    assert {candidate_id for candidate_id in readonly_ids
            if candidates[candidate_id]["widget_candidates"]} == {"xfa:00196"}
    assert candidates["xfa:00196"]["widget_candidates"][0]["value"] == "3640"
    clear_data_label = "Clear Data" if language == "en" else "Effacer les données"
    assert candidates["xfa:00000"]["localization"]["description_candidate"] == clear_data_label
    footnote_ids = {
        candidate_id for candidate_id, field in candidates.items()
        if field["localization"]["description_candidate"] == "Footnote"
        or field["localization"]["description_candidate"] in {f"Note_{n}" for n in range(1, 5)}
    }
    assert footnote_ids == {"xfa:00082", "xfa:00162", "xfa:00194", "xfa:00224"}
    writable_candidates = {
        candidate_id: field for candidate_id, field in candidates.items()
        if len(field["widget_candidates"]) == 1
        and field["value_type_candidate"] in {"text", "identifier", "decimal", "date"}
        and candidate_id not in readonly_ids
    }
    assert set(writable_candidates) == {
        f"xfa:{index:05d}" for index in range(1, 226)
        if index not in {82, 162, 194, 196, 224}
    }
    assert len(writable_candidates) == 220
    assert all(field["review_status"] == "review_required" for field in writable_candidates.values())
    assert all(field["widget_candidates"][0]["display_bbox"]
               for field in writable_candidates.values())
    field_code = candidates["xfa:00004"]
    amount = candidates["xfa:00005"]
    fixed_code_amount = candidates["xfa:00225"]
    assert field_code["value_type_candidate"] == "identifier"
    assert field_code["value_type_method"] == "xfa_code_column_label_v1"
    expected_code_cue = "Field Code" if language == "en" else "Code de zone"
    assert expected_code_cue.casefold() in field_code["localization"]["description_candidate"].casefold()
    assert field_code["review_status"] == "review_required"
    assert amount["value_type_candidate"] == "decimal"
    assert amount["localization"]["description_candidate"]
    assert fixed_code_amount["value_type_candidate"] == "decimal"
    assert fixed_code_amount["value_type_method"] == "xfa_input_type"
    assert "3849" in fixed_code_amount["localization"]["description_candidate"]
    assert "amount" in fixed_code_amount["localization"]["description_candidate"].casefold() \
        or "montant" in fixed_code_amount["localization"]["description_candidate"].casefold()
    mixed_code_amount_ids = {"xfa:00083", "xfa:00163", "xfa:00195", "xfa:00197", "xfa:00225"}
    assert all(candidates[candidate_id]["value_type_candidate"] == "decimal"
               and candidates[candidate_id]["value_type_method"] == "xfa_input_type"
               for candidate_id in mixed_code_amount_ids)
    assert all(candidates[candidate_id]["widget_candidates"][0]["display_bbox"]
               for candidate_id in ("xfa:00001", "xfa:00002", "xfa:00004", "xfa:00005", "xfa:00225"))

    request = ROOT / f"specs/examples/t2sch101-generic-fill.{language}.json"
    example_request = json.loads(request.read_text(encoding="utf-8"))
    example_values = example_request["values"]
    assert set(example_values) == {"xfa:00001", "xfa:00002", "xfa:00004", "xfa:00005", "xfa:00225"}
    assert example_request["template_sha256"] == digest
    values = {}
    for candidate_id, field in writable_candidates.items():
        value_type = field["value_type_candidate"]
        if candidate_id in example_values:
            value = example_values[candidate_id]
        elif value_type == "decimal":
            value = "1234.56"
        elif value_type == "date":
            value = "2025-12-31"
        elif value_type == "text":
            value = "Synthetic T2 input"
        else:
            value = "0100"
        values[candidate_id] = value
    full_request = tmp_path / f"t2sch101-{language}-all-fields.json"
    full_request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest, "values": values,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    field_args = [arg for candidate_id in values for arg in ("--field", candidate_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert {field["candidate_id"]: field["value_status"] for field in blank_result["fields"]} == {
        candidate_id: "blank" for candidate_id in values
    }
    assert {field["candidate_id"]: field["value_type_candidate"]
            for field in blank_result["fields"]}["xfa:00004"] == "identifier"

    output = tmp_path / f"t2sch101-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(full_request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values

    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    native_fields = PdfReader(output, strict=True).get_fields() or {}
    for candidate_id in values:
        native_name = candidates[candidate_id]["native_pdf_field_candidates"][0]
        native_value = values[candidate_id]
        if candidates[candidate_id]["value_type_candidate"] == "date":
            native_value = native_value.replace("-", "")
        assert str(native_fields[native_name].get("/V")) == native_value
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule11_table_header_fill_readback(
    tmp_path, monkeypatch, capsys, language,
):
    """Generic intake recovers column descriptions when XFA only says CellN."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, _ = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH11",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH11"
    assert description["identity"]["source_language"] == language
    assert description["landing_evidence"][0]["purpose_candidate"] == manifest["purpose"]

    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    assert candidates["xfa:00005"]["localization"]["description_candidate"] == (
        "Relationship code (see note) (row 1)" if language == "en"
        else "Code de lien (voir la remarque) (rangée 1)"
    )
    assert candidates["xfa:00006"]["localization"]["description_candidate"] == (
        "Payments (row 1)" if language == "en" else "Paiements (rangée 1)"
    )
    for candidate_id, value_type in {
        "xfa:00002": "text", "xfa:00003": "identifier",
        "xfa:00005": "text", "xfa:00006": "decimal",
    }.items():
        candidate = candidates[candidate_id]
        assert candidate["value_type_candidate"] == value_type
        assert candidate["review_status"] == "review_required"
        assert candidate["widget_candidates"][0]["display_bbox"]
    assert candidates["xfa:00005"]["localization"]["description_method"] == (
        "xfa_table_column_header_v1"
    )
    assert candidates["xfa:00006"]["localization"]["description_method"] == (
        "xfa_table_column_header_v1"
    )

    request = ROOT / f"specs/examples/t2sch11-generic-fill.{language}.json"
    values = json.loads(request.read_text(encoding="utf-8"))["values"]
    assert set(values) == {"xfa:00002", "xfa:00003", "xfa:00005", "xfa:00006"}
    assert json.loads(request.read_text(encoding="utf-8"))["template_sha256"] == digest
    field_args = [arg for candidate_id in values for arg in ("--field", candidate_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])

    output = tmp_path / f"t2sch11-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values

    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule14_reuses_headers_across_long_table(
    tmp_path, monkeypatch, capsys, language,
):
    """Table header recovery reaches later rows and named XFA table subforms."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, _ = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH14",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH14"
    assert description["identity"]["source_language"] == language
    assert description["landing_evidence"][0]["purpose_candidate"] == manifest["purpose"]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    expected_headers = (
        {"xfa:00005": "Name of recipient (please print) (row 1)",
         "xfa:00007": "Royalties (row 1)",
         "xfa:00089": "Name of recipient (please print) (row 13)",
         "xfa:00091": "Royalties (row 13)"}
        if language == "en" else
        {"xfa:00005": "Nom du bénéficiaire (inscrire en lettres moulées) (rangée 1)",
         "xfa:00007": "Redevances (rangée 1)",
         "xfa:00089": "Nom du bénéficiaire (inscrire en lettres moulées) (rangée 13)",
         "xfa:00091": "Redevances (rangée 13)"}
    )
    for candidate_id, header in expected_headers.items():
        candidate = candidates[candidate_id]
        assert candidate["localization"]["description_candidate"] == header
        assert candidate["localization"]["description_method"] == "xfa_table_column_header_v1"
        assert candidate["review_status"] == "review_required"
        assert candidate["widget_candidates"][0]["display_bbox"]

    request = ROOT / f"specs/examples/t2sch14-generic-fill.{language}.json"
    values = json.loads(request.read_text(encoding="utf-8"))["values"]
    assert set(values) == {"xfa:00002", "xfa:00003", "xfa:00005", "xfa:00089", "xfa:00091"}
    assert json.loads(request.read_text(encoding="utf-8"))["template_sha256"] == digest
    field_args = [arg for candidate_id in values for arg in ("--field", candidate_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])

    output = tmp_path / f"t2sch14-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule9_header_text_preserves_punctuation(
    tmp_path, monkeypatch, capsys, language,
):
    """Table cell descriptions retain punctuation and transfer across 14 rows."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, _ = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH9",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH9"
    assert description["identity"]["source_language"] == language
    assert description["landing_evidence"][0]["purpose_candidate"] == manifest["purpose"]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    expected_headers = (
        {"xfa:00005": "Name (row 1)",
         "xfa:00007": "Business number (see note 1) (row 1)",
         "xfa:00122": "Name (row 14)",
         "xfa:00130": "Book value of capital stock (row 14)"}
        if language == "en" else
        {"xfa:00005": "Raison sociale (rangée 1)",
         "xfa:00007": "Numéro d'entreprise (lisez la remarque 1) (rangée 1)",
         "xfa:00122": "Raison sociale (rangée 14)",
         "xfa:00130": "Valeur aux livres du capital-actions (rangée 14)"}
    )
    for candidate_id, header in expected_headers.items():
        candidate = candidates[candidate_id]
        assert candidate["localization"]["description_candidate"] == header
        assert candidate["localization"]["description_method"] == "xfa_table_column_header_v1"
        assert candidate["review_status"] == "review_required"
        assert candidate["widget_candidates"][0]["display_bbox"]

    request = ROOT / f"specs/examples/t2sch9-generic-fill.{language}.json"
    values = json.loads(request.read_text(encoding="utf-8"))["values"]
    assert set(values) == {"xfa:00002", "xfa:00003", "xfa:00005", "xfa:00122", "xfa:00130"}
    assert json.loads(request.read_text(encoding="utf-8"))["template_sha256"] == digest
    field_args = [arg for candidate_id in values for arg in ("--field", candidate_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"t2sch9-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule430_multi_page_tables_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """Six XFA tables retain separate headers across pages and row blocks."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, _ = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH430",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH430"
    assert description["identity"]["source_language"] == language
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    expected_headers = (
        {"xfa:00006": "A1 SkilledTradesBC identification number (or SIN or name of employee) (row 1)",
         "xfa:00007": "B1 Name of program (row 1)",
         "xfa:00008": "C1 Salary and wages* (row 1)",
         "xfa:00009": "D1 Column C1 × (row 1)",
         "xfa:00010": "E1 Lesser of column D1 or $5,250 (row 1)",
         "xfa:00021": "A1 SkilledTradesBC identification number (or SIN or name of employee) (row 4)",
         "xfa:00022": "B1 Name of program (row 4)",
         "xfa:00023": "C1 Salary and wages* (row 4)",
         "xfa:00024": "D1 Column C1 × (row 4)",
         "xfa:00025": "E1 Lesser of column D1 or $5,250 (row 4)",
         "xfa:00125": "A6 SkilledTradesBC identification number (or SIN or name of employee) (row 1)",
         "xfa:00126": "B6 Name of program (row 1)",
         "xfa:00127": "C6 Salary and wages* (row 1)",
         "xfa:00128": "D6 Column C6 × (row 1)",
         "xfa:00129": "E6 Lesser of column D6 or $7,875 (row 1)",
         "xfa:00140": "A6 SkilledTradesBC identification number (or SIN or name of employee) (row 4)",
         "xfa:00141": "B6 Name of program (row 4)",
         "xfa:00142": "C6 Salary and wages* (row 4)",
         "xfa:00143": "D6 Column C6 × (row 4)",
         "xfa:00144": "E6 Lesser of column D6 or $7,875 (row 4)"}
        if language == "en" else
        {"xfa:00006": "A1 Numéro d'identification du SkilledTradesBC (ou NAS ou nom de l'employé) (rangée 1)",
         "xfa:00007": "B1 Nom du programme (rangée 1)",
         "xfa:00008": "C1 Salaires et traitements* (rangée 1)",
         "xfa:00009": "D1 Colonne C1 × (rangée 1)",
         "xfa:00010": "E1 Le moins élevé : colonne D1 ou 5 250 $ (rangée 1)",
         "xfa:00021": "A1 Numéro d'identification du SkilledTradesBC (ou NAS ou nom de l'employé) (rangée 4)",
         "xfa:00022": "B1 Nom du programme (rangée 4)",
         "xfa:00023": "C1 Salaires et traitements* (rangée 4)",
         "xfa:00024": "D1 Colonne C1 × (rangée 4)",
         "xfa:00025": "E1 Le moins élevé : colonne D1 ou 5 250 $ (rangée 4)",
         "xfa:00125": "A6 Numéro d'identification du SkilledTradesBC (ou NAS ou nom de l'employé) (rangée 1)",
         "xfa:00126": "B6 Nom du programme (rangée 1)",
         "xfa:00127": "C6 Salaires et traitements* (rangée 1)",
         "xfa:00128": "D6 Colonne C6 × (rangée 1)",
         "xfa:00129": "E6 Le moins élevé : colonne D6 ou 7 875 $ (rangée 1)",
         "xfa:00140": "A6 Numéro d'identification du SkilledTradesBC (ou NAS ou nom de l'employé) (rangée 4)",
         "xfa:00141": "B6 Nom du programme (rangée 4)",
         "xfa:00142": "C6 Salaires et traitements* (rangée 4)",
         "xfa:00143": "D6 Colonne C6 × (rangée 4)",
         "xfa:00144": "E6 Le moins élevé : colonne D6 ou 7 875 $ (rangée 4)"}
    )
    for candidate_id, header in expected_headers.items():
        candidate = candidates[candidate_id]
        assert candidate["localization"]["description_candidate"] == header
        assert candidate["localization"]["description_method"] == "xfa_table_column_header_v1"
        assert candidate["review_status"] == "review_required"
        assert candidate["widget_candidates"][0]["display_bbox"]
    for candidate_id in (
        "xfa:00006", "xfa:00007", "xfa:00021", "xfa:00022",
        "xfa:00125", "xfa:00126", "xfa:00140", "xfa:00141",
    ):
        assert candidates[candidate_id]["value_type_candidate"] == "text"
    for candidate_id in (
        "xfa:00008", "xfa:00009", "xfa:00010", "xfa:00023", "xfa:00024", "xfa:00025",
        "xfa:00127", "xfa:00128", "xfa:00129", "xfa:00142", "xfa:00143", "xfa:00144",
    ):
        assert candidates[candidate_id]["value_type_candidate"] == "decimal"

    request = ROOT / f"specs/examples/t2sch430-generic-fill.{language}.json"
    values = json.loads(request.read_text(encoding="utf-8"))["values"]
    field_ids = [f"xfa:{index:05d}" for index in (
        *range(6, 11), *range(21, 26), *range(125, 130), *range(140, 145),
    )]
    assert set(values) == set(field_ids)
    assert json.loads(request.read_text(encoding="utf-8"))["template_sha256"] == digest
    field_args = [arg for candidate_id in field_ids for arg in ("--field", candidate_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"t2sch430-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule340_no_bind_calculation_tables_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """No-bind numericEdit controls fill through unique native PDF widgets."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH340",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    assert manifest["purpose_status"] == "source_text_candidate"
    assert manifest["purpose"]
    assert by_language[language]["landing_page_purpose_candidate"] == manifest["purpose"]
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH340"
    assert description["identity"]["source_language"] == language
    assert description["identity"]["source_title"] == manifest["title"].split(" ", 1)[1]
    assert description["landing_evidence"][0]["purpose_candidate"] == manifest["purpose"]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    headers = (
        {
            "xfa:00014": "Amount of Nova Scotia R&D tax credit you originally calculated for the particular property you acquired, or the original user's tax credit where you acquired the property from a non-arm's-length party, as described in the note above (row 1)",
            "xfa:00016": "Amount from column 700 or 710, whichever is less (row 1)",
            "xfa:00026": "Amount of Nova Scotia R&D tax credit you originally calculated for the particular property you acquired, or the original user's tax credit where you acquired the property from a non-arm's-length party, as described in the note above (row 5)",
            "xfa:00028": "Amount from column 700 or 710, whichever is less (row 5)",
            "xfa:00045": "Amount determined by the formula (H × I) – J (using the columns on page 2) (row 1)",
            "xfa:00047": "Amount from column K or L, whichever is less (row 1)",
            "xfa:00057": "Amount determined by the formula (H × I) – J (using the columns on page 2) (row 5)",
            "xfa:00059": "Amount from column K or L, whichever is less (row 5)",
        }
        if language == "en" else
        {
            "xfa:00014": "Montant du crédit d'impôt de la Nouvelle-Écosse pour la R&D calculé initialement à l'égard du bien particulier que la société a acquis (ou le crédit d'impôt de l'utilisateur initial, si vous avez acquis le bien d'une personne ayant un lien de dépendance avec vous, comme il est décrit à la remarque ci-dessus) (rangée 1)",
            "xfa:00016": "Le moins élevé des montants indiqués aux colonnes 700 et 710 (rangée 1)",
            "xfa:00026": "Montant du crédit d'impôt de la Nouvelle-Écosse pour la R&D calculé initialement à l'égard du bien particulier que la société a acquis (ou le crédit d'impôt de l'utilisateur initial, si vous avez acquis le bien d'une personne ayant un lien de dépendance avec vous, comme il est décrit à la remarque ci-dessus) (rangée 5)",
            "xfa:00028": "Le moins élevé des montants indiqués aux colonnes 700 et 710 (rangée 5)",
            "xfa:00045": "Montant calculé selon la formule (H x I) – J (utilisez les colonnes de la page 2) (rangée 1)",
            "xfa:00047": "Le moins élevé des montants aux colonnes K et L (rangée 1)",
            "xfa:00057": "Montant calculé selon la formule (H x I) – J (utilisez les colonnes de la page 2) (rangée 5)",
            "xfa:00059": "Le moins élevé des montants aux colonnes K et L (rangée 5)",
        }
    )
    field_ids = [f"xfa:{index:05d}" for index in (
        *range(14, 17), *range(26, 29), *range(45, 48), *range(57, 60),
    )]
    for candidate_id in field_ids:
        candidate = candidates[candidate_id]
        assert candidate["value_type_candidate"] == "decimal"
        assert candidate["review_status"] == "review_required"
        assert candidate["widget_candidates"][0]["display_bbox"]
        assert candidate["dataset_status"] == "explicit_no_bind"
    for candidate_id, expected in headers.items():
        assert candidates[candidate_id]["localization"]["description_candidate"] == expected

    request_path = ROOT / f"specs/examples/t2sch340-generic-fill.{language}.json"
    request = json.loads(request_path.read_text(encoding="utf-8"))
    values = request["values"]
    assert set(values) == set(field_ids)
    assert request["template_sha256"] == digest
    field_args = [arg for candidate_id in field_ids for arg in ("--field", candidate_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"t2sch340-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request_path), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    assert all(field["evidence"][0]["page_index"] in (1, 2)
               for field in fill_result["written"])
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule341_identity_and_amount_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """The one-page schedule fills identity and amount controls without a manifest."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH341",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    assert by_language[language]["landing_page_purpose_candidate"] == manifest["purpose"]
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH341"
    assert description["identity"]["source_language"] == language
    assert description["identity"]["source_title"] == manifest["title"].split(" ", 1)[1]
    assert description["landing_evidence"][0]["purpose_candidate"] == manifest["purpose"]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    expected = (
        {
            "xfa:00001": ("Corporation's name.", "text"),
            "xfa:00002": ("Business number. 9 digits, 2 letters, and 4 digits.", "identifier"),
            "xfa:00004": ("Amount 1A. Line 400 of the T2 return.", "decimal"),
            "xfa:00006": ("Amount 1C. Line 428 of the T2 return.", "decimal"),
        }
        if language == "en" else
        {
            "xfa:00001": ("Nom de la société.", "text"),
            "xfa:00002": ("Numéro d'entreprise. 9 chiffres, 2 lettres et 4 chiffres.", "identifier"),
            "xfa:00004": ("Montant 1A. Ligne 400 de la déclaration T2.", "decimal"),
            "xfa:00006": ("Montant 1C. Ligne 428 de la déclaration T2.", "decimal"),
        }
    )
    for candidate_id, (label, value_type) in expected.items():
        field = candidates[candidate_id]
        assert field["localization"]["description_candidate"] == label
        assert field["value_type_candidate"] == value_type
        assert field["review_status"] == "review_required"
        assert field["widget_candidates"][0]["display_bbox"]
    request_path = ROOT / f"specs/examples/t2sch341-generic-fill.{language}.json"
    request = json.loads(request_path.read_text(encoding="utf-8"))
    values = request["values"]
    field_ids = list(expected)
    assert set(values) == set(field_ids)
    assert request["template_sha256"] == digest
    field_args = [arg for candidate_id in field_ids for arg in ("--field", candidate_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"t2sch341-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request_path), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule346_localized_table_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """English Cell and French Cellule table paths both fill by exact widget."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH346",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    assert by_language[language]["landing_page_purpose_candidate"] == manifest["purpose"]
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH346"
    assert description["identity"]["source_language"] == language
    assert description["identity"]["source_title"] == manifest["title"].split(" ", 1)[1]
    assert description["landing_evidence"][0]["purpose_candidate"] == manifest["purpose"]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    expected_headers = (
        {
            "xfa:00042": "Column 1. Amounts from column F1 in Part 4 of Schedule 7. Row 1.",
            "xfa:00043": "Column 2. Amounts from column K1 in Part 4 of Schedule 7 multiplied by 700,000 divided by 500,000. Row 1.",
            "xfa:00044": "Column 3. Column 1 minus column 2, if negative, enter 0. Row 1.",
            "xfa:00045": "Column 4. Lesser of columns 1 and 2, if column 1 is negative, enter 0. Row 1.",
            "xfa:00050": "Column 1. Amounts from column F1 in Part 4 of Schedule 7. Row 3.",
            "xfa:00051": "Column 2. Amounts from column K1 in Part 4 of Schedule 7 multiplied by 700,000 divided by 500,000. Row 3.",
            "xfa:00052": "Column 3. Column 1 minus column 2, if negative, enter 0. Row 3.",
            "xfa:00053": "Column 4. Lesser of columns 1 and 2, if column 1 is negative, enter 0. Row 3.",
            "xfa:00054": "Amount 2H. Column 1 minus column 2. If negative, enter 0. Totals.",
            "xfa:00055": "Amount 2I. Lesser of columns 1 and 2. If column 1 is negative, enter 0. Totals.",
        }
        if language == "en" else
        {
            "xfa:00042": "Colonne 1. Montants de la colonne F1 de la section 4 de l'annexe 7. Rangée 1.",
            "xfa:00043": "Colonne 2. Montants de la colonne K1 de la section 4 de l'annexe 7 multipliés par 700 000 divisé par 500 000. Rangée 1.",
            "xfa:00044": "Colonne 3. Colonne 1 moins colonne 2, si négatif, inscrivez 0. Rangée 1.",
            "xfa:00045": "Colonne 4. Le montant le moins élevé des colonnes 1 et 2, si le montant à la colonne 1 est négatif, inscrivez 0. Rangée 1.",
            "xfa:00050": "Colonne 1. Montants de la colonne F1 de la section 4 de l'annexe 7. Rangée 3.",
            "xfa:00051": "Colonne 2. Montants de la colonne K1 de la section 4 de l'annexe 7 multipliés par 700 000 divisé par 500 000. Rangée 3.",
            "xfa:00052": "Colonne 3. Colonne 1 moins colonne 2, si négatif, inscrivez 0. Rangée 3.",
            "xfa:00053": "Colonne 4. Le montant le moins élevé des colonnes 1 et 2, si le montant à la colonne 1 est négatif, inscrivez 0. Rangée 3.",
            "xfa:00054": "Montant 2H. Colonne 3. Colonne 1 moins colonne 2. Si négatif, inscrivez 0. Totaux.",
            "xfa:00055": "Montant 2I. Colonne 4. Le montant le moins élevé des colonnes 1 et 2. Si le montant à la colonne 1 est négatif, inscrivez 0. Totaux.",
        }
    )
    table_ids = list(expected_headers)
    field_ids = ["xfa:00001", "xfa:00002", *table_ids]
    for candidate_id in field_ids:
        candidate = candidates[candidate_id]
        assert candidate["value_type_candidate"] in ("text", "identifier", "decimal")
        assert candidate["review_status"] == "review_required"
        assert candidate["widget_candidates"][0]["display_bbox"]
    for candidate_id, header in expected_headers.items():
        assert candidates[candidate_id]["localization"]["description_candidate"] == header
        assert candidates[candidate_id]["value_type_candidate"] == "decimal"
    request_path = ROOT / f"specs/examples/t2sch346-generic-fill.{language}.json"
    request = json.loads(request_path.read_text(encoding="utf-8"))
    values = request["values"]
    assert set(values) == set(field_ids)
    assert request["template_sha256"] == digest
    field_args = [arg for candidate_id in field_ids for arg in ("--field", candidate_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"t2sch346-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request_path), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule347_certificate_rows_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """Tooltip-derived table headers extend through all certificate rows."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH347",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    assert by_language[language]["landing_page_purpose_candidate"]
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH347"
    assert description["identity"]["source_language"] == language
    assert description["identity"]["source_title"] == manifest["title"].split(" ", 1)[1]
    purpose = description["landing_evidence"][0]
    assert purpose["purpose_method"] == "pdf-first-page-purpose-bullet-v1"
    assert purpose["evidence_method"] == "pdf-first-page-purpose-bullet-v1"
    assert purpose["artifact_sha256"] == digest
    if language == "en":
        assert purpose["purpose_candidate"].startswith("Use this schedule if your corporation")
    else:
        assert purpose["purpose_candidate"].startswith("Utilisez cette annexe si votre société")

    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    expected = (
        {
            "xfa:00004": ("Certificate number (row 2)", "identifier"),
            "xfa:00005": ("Nova Scotia digital media tax credit (row 2)", "decimal"),
            "xfa:00018": ("Certificate number (row 9)", "identifier"),
            "xfa:00019": ("Nova Scotia digital media tax credit (row 9)", "decimal"),
            "xfa:00052": ("Certificate number (row 26)", "identifier"),
            "xfa:00053": ("Nova Scotia digital media tax credit (row 26)", "decimal"),
        }
        if language == "en" else
        {
            "xfa:00004": ("Numéro du certificat (rangée 2)", "identifier"),
            "xfa:00005": ("Crédit d'impôt de la Nouvelle-Écosse pour médias numériques (rangée 2)", "decimal"),
            "xfa:00018": ("Numéro du certificat (rangée 9)", "identifier"),
            "xfa:00019": ("Crédit d'impôt de la Nouvelle-Écosse pour médias numériques (rangée 9)", "decimal"),
            "xfa:00052": ("Numéro du certificat (rangée 26)", "identifier"),
            "xfa:00053": ("Crédit d'impôt de la Nouvelle-Écosse pour médias numériques (rangée 26)", "decimal"),
        }
    )
    field_ids = ["xfa:00001", "xfa:00002", *expected, "xfa:00054"]
    for candidate_id, (label, value_type) in expected.items():
        candidate = candidates[candidate_id]
        assert candidate["localization"]["description_candidate"] == label
        assert candidate["localization"]["description_method"] == "xfa_table_column_header_v1"
        assert candidate["value_type_candidate"] == value_type
    for candidate_id in field_ids:
        assert candidates[candidate_id]["review_status"] == "review_required"
        assert candidates[candidate_id]["widget_candidates"][0]["display_bbox"]

    request_path = ROOT / f"specs/examples/t2sch347-generic-fill.{language}.json"
    request = json.loads(request_path.read_text(encoding="utf-8"))
    values = request["values"]
    assert set(values) == set(field_ids)
    assert request["template_sha256"] == digest
    field_args = [arg for candidate_id in field_ids for arg in ("--field", candidate_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"t2sch347-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request_path), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule348_certificate_table_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """Generic intake fills first/last certificate rows and total without mappings."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH348",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    assert by_language[language]["landing_page_purpose_candidate"] == manifest["purpose"]
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH348"
    assert description["identity"]["source_language"] == language
    assert description["identity"]["source_title"] == manifest["title"].split(" ", 1)[1]
    assert description["landing_evidence"][0]["purpose_candidate"] == manifest["purpose"]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    expected = (
        {
            "xfa:00004": ("Line 100. Certificate number. Row 1.", "identifier"),
            "xfa:00005": ("Line 200. Amount of Nova Scotia digital animation tax credit. Row 1.", "decimal"),
            "xfa:00040": ("Line 100. Certificate number. Row 19.", "identifier"),
            "xfa:00041": ("Line 200. Amount of Nova Scotia digital animation tax credit. Row 19.", "decimal"),
        }
        if language == "en" else
        {
            "xfa:00004": ("Ligne 100. Numéro du certificat. Rangée 1.", "identifier"),
            "xfa:00005": ("Ligne 200. Montant du crédit d'impôt de la Nouvelle-Écosse pour l'animation numérique. Rangée 1.", "decimal"),
            "xfa:00040": ("Ligne 100. Numéro du certificat. Rangée 19.", "identifier"),
            "xfa:00041": ("Ligne 200. Montant du crédit d'impôt de la Nouvelle-Écosse pour l'animation numérique. Rangée 19.", "decimal"),
        }
    )
    field_ids = ["xfa:00001", "xfa:00002", *expected, "xfa:00042"]
    for candidate_id, (label, value_type) in expected.items():
        candidate = candidates[candidate_id]
        assert candidate["localization"]["description_candidate"] == label
        assert candidate["value_type_candidate"] == value_type
    for candidate_id in field_ids:
        assert candidates[candidate_id]["review_status"] == "review_required"
        assert candidates[candidate_id]["widget_candidates"][0]["display_bbox"]
    request_path = ROOT / f"specs/examples/t2sch348-generic-fill.{language}.json"
    request = json.loads(request_path.read_text(encoding="utf-8"))
    values = request["values"]
    assert set(values) == set(field_ids)
    assert request["template_sha256"] == digest
    field_args = [arg for candidate_id in field_ids for arg in ("--field", candidate_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"t2sch348-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request_path), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule351_certificate_table_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """Generic no-manifest path fills Schedule 351 certificate rows and total."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH351",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    assert by_language[language]["landing_page_purpose_candidate"] == manifest["purpose"]
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH351"
    assert description["identity"]["source_language"] == language
    assert description["identity"]["source_title"] == manifest["title"].split(" ", 1)[1]
    assert description["landing_evidence"][0]["purpose_candidate"] == manifest["purpose"]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    expected = (
        {
            "xfa:00004": ("Line 100. Certificate number. Row 1.", "identifier"),
            "xfa:00005": ("Line 200. Amount of Nova Scotia capital investment tax credit. Row 1.", "decimal"),
            "xfa:00040": ("Line 100. Certificate number. Row 19.", "identifier"),
            "xfa:00041": ("Line 200. Amount of Nova Scotia capital investment tax credit. Row 19.", "decimal"),
        }
        if language == "en" else
        {
            "xfa:00004": ("Ligne 100. Numéro du certificat. Rangée 1.", "identifier"),
            "xfa:00005": ("Ligne 200. Montant du crédit d'impôt de la Nouvelle-Écosse à l'investissement. Rangée 1.", "decimal"),
            "xfa:00040": ("Ligne 100. Numéro du certificat. Rangée 19.", "identifier"),
            "xfa:00041": ("Ligne 200. Montant du crédit d'impôt de la Nouvelle-Écosse à l'investissement. Rangée 19.", "decimal"),
        }
    )
    field_ids = ["xfa:00001", "xfa:00002", *expected, "xfa:00042"]
    for candidate_id, (label, value_type) in expected.items():
        candidate = candidates[candidate_id]
        assert candidate["localization"]["description_candidate"] == label
        assert candidate["value_type_candidate"] == value_type
    for candidate_id in field_ids:
        assert candidates[candidate_id]["review_status"] == "review_required"
        assert candidates[candidate_id]["widget_candidates"][0]["display_bbox"]
    request_path = ROOT / f"specs/examples/t2sch351-generic-fill.{language}.json"
    request = json.loads(request_path.read_text(encoding="utf-8"))
    values = request["values"]
    assert set(values) == set(field_ids)
    assert request["template_sha256"] == digest
    field_args = [arg for candidate_id in field_ids for arg in ("--field", candidate_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"t2sch351-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request_path), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule352_no_bind_financial_institution_tax_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """Unique native widgets allow generic fills when numeric XFA fields lack binds."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH352",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    purpose_candidate = by_language[language]["landing_page_purpose_candidate"]
    assert purpose_candidate
    assert by_language[language]["landing_page_purpose_method"] == "pdf-first-page-purpose-bullet-v1"
    assert purpose_candidate.startswith(
        "For use by corporations" if language == "en"
        else "Cette annexe est à l'usage des sociétés"
    )
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH352"
    assert description["identity"]["source_language"] == language
    assert description["identity"]["source_title"] == manifest["title"].split(" ", 1)[1]
    purpose = description["landing_evidence"][0]
    assert purpose["purpose_candidate"] == purpose_candidate
    assert purpose["purpose_method"] == by_language[language]["landing_page_purpose_method"]
    assert purpose["landing_url"] == manifest["landing_url"]
    assert purpose["evidence_method"] == "pdf-first-page-purpose-bullet-v1"
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    expected = (
        {
            "xfa:00001": ("Corporation's name.", "text"),
            "xfa:00002": ("Business number. 9 digits, 2 letters, and 4 digits.", "identifier"),
            "xfa:00004": ("Line 110. Capital for the year. Amount from line 190 or 290 of Schedule 38, whichever applies.", "decimal"),
            "xfa:00006": ("Line 120. Capital deduction claimed for the year.", "decimal"),
            "xfa:00007": ("Amount 1A. Excess amount. Line 110 minus line 120, if negative, enter 0. Instance 1.", "decimal"),
            "xfa:00026": ("Line 130. Nova Scotia taxable capital in excess of capital deduction for the year. Amount 1A, 1C, or 1G, whichever applies. Instance 1.", "decimal"),
            "xfa:00028": ("Amount 2A. Line 130 multiplied by 4%.", "decimal"),
            "xfa:00032": ("Line 150. Nova Scotia financial institutions capital tax. Amount 2A or amount 2B, whichever applies.", "decimal"),
        }
        if language == "en" else
        {
            "xfa:00001": ("Nom de la société.", "text"),
            "xfa:00002": ("Numéro d'entreprise. 9 chiffres, 2 lettres et 4 chiffres.", "identifier"),
            "xfa:00004": ("Ligne 110. Capital pour l'année. Montant de la ligne 190 ou 290 de l'annexe 38, selon le cas.", "decimal"),
            "xfa:00006": ("Ligne 120. Abattement de capital demandé pour l'année.", "decimal"),
            "xfa:00007": ("Montant 1A. Montant excédent. Ligne 110 moins ligne 120, si négatif, inscrivez 0. Cas 1.", "decimal"),
            "xfa:00026": ("Ligne 130. Capital imposable de la Nouvelle-Écosse qui dépasse l'abattement de capital pour l'année. Montant 1A, 1C ou 1G, selon le cas. Cas 1.", "decimal"),
            "xfa:00028": ("Montant 2A. Ligne 130 multipliée par 4 pour cent.", "decimal"),
            "xfa:00032": ("Ligne 150. Impôt sur le capital des institutions financières de la Nouvelle-Écosse. Le montant 2A ou le montant 2B, selon le cas.", "decimal"),
        }
    )
    field_ids = list(expected)
    for candidate_id, (label, value_type) in expected.items():
        candidate = candidates[candidate_id]
        assert candidate["localization"]["description_candidate"] == label
        assert candidate["value_type_candidate"] == value_type
        assert candidate["review_status"] == "review_required"
        assert candidate["widget_candidates"][0]["display_bbox"]
        if value_type == "decimal":
            assert candidate["dataset_status"] == "explicit_no_bind"
            assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"
    request_path = ROOT / f"specs/examples/t2sch352-generic-fill.{language}.json"
    request = json.loads(request_path.read_text(encoding="utf-8"))
    values = request["values"]
    assert set(values) == set(field_ids)
    assert request["template_sha256"] == digest
    field_args = [arg for candidate_id in field_ids for arg in ("--field", candidate_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"t2sch352-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request_path), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
@pytest.mark.parametrize("form_id", ("T2SCH349", "T2SCH350"))
def test_manifest_free_t2_schedule349_350_credit_carryback_and_carryforward_roundtrip(
    tmp_path, monkeypatch, capsys, language, form_id,
):
    """Adjacent Nova Scotia credit schedules roundtrip dates and carryforwards."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, form_id,
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    purpose_candidate = by_language[language]["landing_page_purpose_candidate"]
    assert purpose_candidate
    expected_purpose = {
        ("T2SCH349", "en"): "You can claim a 15% non-refundable Nova Scotia innovation equity tax credit",
        ("T2SCH349", "fr"): "Vous pouvez demander un crédit d'impôt non remboursable de 15 %",
        ("T2SCH350", "en"): "You can claim a 15% non-refundable Nova Scotia venture capital tax credit",
        ("T2SCH350", "fr"): "Vous pouvez demander un crédit d'impôt non remboursable de 15 % pour le capital de risque",
    }[(form_id, language)]
    assert purpose_candidate.startswith(expected_purpose)
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == form_id
    assert description["identity"]["source_language"] == language
    assert description["identity"]["source_title"] == manifest["title"].split(" ", 1)[1]
    purpose = description["landing_evidence"][0]
    assert purpose["purpose_candidate"] == purpose_candidate
    assert purpose["purpose_method"] == by_language[language]["landing_page_purpose_method"]
    assert purpose["landing_url"] == manifest["landing_url"]

    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    expected_descriptions = (
        {
            "xfa:00001": "Corporation's name.",
            "xfa:00002": "Business number. 9 digits, 2 letters, and 4 digits.",
            "xfa:00003": "Tax year-end date. Year 4 digits. Month 2 digits. Day 2 digits.",
            "xfa:00004": "Tax credit certificate number (row 1)",
            "xfa:00005": "Amount of Nova Scotia innovation equity tax credit (row 1)",
            "xfa:00012": "Tax credit certificate number (row 5)",
            "xfa:00013": "Amount of Nova Scotia innovation equity tax credit (row 5)",
            "xfa:00014": "Amount A. Current-year credit earned. Total of column 102.",
            "xfa:00015": "Line 100. Current-year credit earned. Amount A from Part 1.",
            "xfa:00022": "Line 160. Credit claimed in the current year. Enter on line 562 of Schedule 5, Tax Calculation Supplementary – Corporations.",
            "xfa:00023": "Amount D. Credit carried back to previous tax year. Amount F from Part 3.",
            "xfa:00027": "Tax year in which to apply the credit. First previous tax year ending on. Year 4 digits. Month 2 digits. Day 2 digits.",
            "xfa:00028": "Line 901. Credit to be applied, first previous tax year.",
            "xfa:00029": "Tax year in which to apply the credit. Second previous tax year ending on. Year 4 digits. Month 2 digits. Day 2 digits.",
            "xfa:00030": "Line 902. Credit to be applied, second previous tax year.",
            "xfa:00031": "Tax year in which to apply the credit. Third previous tax year ending on. Year 4 digits. Month 2 digits. Day 2 digits.",
            "xfa:00032": "Line 903. Credit to be applied, third previous tax year.",
            "xfa:00033": "Amount F. Total. Add lines 901, 902, and 903. Enter the result at amount D in Part 2.",
            "xfa:00048": "Year of origin. Current tax year ending on. Year 4 digits. Month 2 digits. Day 2 digits.",
            "xfa:00049": "Credit available for carryforward. Current tax year.",
            "xfa:00050": "Amount G. Total. Equals line 200 in Part 2.",
        }
        if language == "en" else
        {
            "xfa:00001": "Nom de la société.",
            "xfa:00002": "Numéro d'entreprise. 9 chiffres, 2 lettres et 4 chiffres.",
            "xfa:00003": "Fin de l'année d'imposition. Année 4 chiffres. Mois 2 chiffres. Jour 2 chiffres.",
            "xfa:00004": "Numéro de certificat de crédit d'impôt (rangée 1)",
            "xfa:00005": "Montant du crédit pour placements en capital de risque pour l'innovation de la Nouvelle-Écosse (rangée 1)",
            "xfa:00012": "Numéro de certificat de crédit d'impôt (rangée 5)",
            "xfa:00013": "Montant du crédit pour placements en capital de risque pour l'innovation de la Nouvelle-Écosse (rangée 5)",
            "xfa:00014": "Montant A. Crédit gagné dans l'année courante. Total de la colonne 102.",
            "xfa:00015": "Ligne 100. Crédit gagné dans l'année courante. Montant A de la section 1.",
            "xfa:00022": "Ligne 160. Crédit demandé dans l'année courante. Inscrivez-le à la ligne 562 de l'annexe 5, Calcul supplémentaire de l'impôt – Sociétés.",
            "xfa:00023": "Montant D. Crédit reporté aux années d'imposition précédentes. Montant F de la section 3.",
            "xfa:00027": "Année d'imposition à laquelle vous appliquez le crédit. Première année d'imposition précédente se terminant le. Année 4 chiffres. Mois 2 chiffres. Jour 2 chiffres.",
            "xfa:00028": "Ligne 901. Crédit à appliquer. Première année d'imposition précédente.",
            "xfa:00029": "Année d'imposition à laquelle vous appliquez le crédit. Deuxième année d'imposition précédente se terminant le. Année 4 chiffres. Mois 2 chiffres. Jour 2 chiffres.",
            "xfa:00030": "Ligne 902. Crédit à appliquer. Deuxième année d'imposition précédente.",
            "xfa:00031": "Année d'imposition à laquelle vous appliquez le crédit. Troisième année d'imposition précédente se terminant le. Année 4 chiffres. Mois 2 chiffres. Jour 2 chiffres.",
            "xfa:00032": "Ligne 903. Crédit à appliquer. Troisième année d'imposition précédente.",
            "xfa:00033": "Montant F. Total. Additionnez les lignes 901, 902 et 903. Inscrivez la somme au montant D de la section 2.",
            "xfa:00048": "Année d'origine. Année d'imposition courante se terminant le. Année 4 chiffres. Mois 2 chiffres. Jour 2 chiffres.",
            "xfa:00049": "Crédit disponible à reporter à une année suivante. Année d'imposition courante.",
            "xfa:00050": "Montant G. Total. Égal à la ligne 200 de la section 2.",
        }
    )
    if form_id == "T2SCH350":
        if language == "en":
            expected_descriptions["xfa:00005"] = "Amount of Nova Scotia venture capital tax credit (row 1)"
            expected_descriptions["xfa:00013"] = "Amount of Nova Scotia venture capital tax credit (row 5)"
            expected_descriptions["xfa:00022"] = "Line 160. Credit claimed in the current year. Enter on line 563 of Schedule 5, Tax Calculation Supplementary – Corporations."
            expected_descriptions["xfa:00028"] = "Line 901. Credit to be applied. First previous tax year."
            expected_descriptions["xfa:00030"] = "Line 902. Credit to be applied. Second previous tax year."
            expected_descriptions["xfa:00032"] = "Line 903. Credit to be applied. Third previous tax year."
            expected_descriptions["xfa:00049"] = "Credit available for carryforward for the current tax year."
        else:
            expected_descriptions["xfa:00005"] = "Montant du crédit pour le capital de risque de la Nouvelle-Écosse (rangée 1)"
            expected_descriptions["xfa:00013"] = "Montant du crédit pour le capital de risque de la Nouvelle-Écosse (rangée 5)"
            expected_descriptions["xfa:00022"] = "Ligne 160. Crédit demandé dans l'année courante. Inscrivez-le à la ligne 563 de l'annexe 5, Calcul supplémentaire de l'impôt – Sociétés."
    field_ids = list(expected_descriptions)
    for candidate_id, label in expected_descriptions.items():
        candidate = candidates[candidate_id]
        assert candidate["localization"]["description_candidate"] == label
        expected_type = (
                "decimal" if candidate_id in {
                "xfa:00005", "xfa:00013", "xfa:00014", "xfa:00015", "xfa:00022", "xfa:00023",
                "xfa:00028", "xfa:00030", "xfa:00032", "xfa:00033", "xfa:00049", "xfa:00050",
                } else "date" if candidate_id in {
                    "xfa:00003", "xfa:00027", "xfa:00029", "xfa:00031", "xfa:00048",
                } else "text"
        )
        if candidate_id in {"xfa:00002", "xfa:00004", "xfa:00012"}:
            expected_type = "identifier"
        assert candidate["value_type_candidate"] == expected_type
        assert candidate["review_status"] == "review_required"
        assert candidate["widget_candidates"][0]["display_bbox"]
        if expected_type == "decimal":
            assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"

    request_path = ROOT / f"specs/examples/{form_id.lower()}-generic-fill.{language}.json"
    request = json.loads(request_path.read_text(encoding="utf-8"))
    values = request["values"]
    assert set(values) == set(field_ids)
    assert request["template_sha256"] == digest
    field_args = [arg for candidate_id in field_ids for arg in ("--field", candidate_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"{form_id.lower()}-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request_path), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule360_three_page_rd_credit_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """Three-page R&D calculations and repeated no-bind table cells roundtrip."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH360",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    purpose_candidate = by_language[language]["landing_page_purpose_candidate"]
    assert purpose_candidate
    assert purpose_candidate.startswith(
        "Use this schedule if you are a corporation with a permanent establishment"
        if language == "en" else
        "Remplissez cette annexe si vous êtes une société ayant un établissement stable"
    )
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH360"
    assert description["identity"]["source_language"] == language
    assert description["identity"]["source_title"] == manifest["title"].split(" ", 1)[1]
    purpose = description["landing_evidence"][0]
    assert purpose["purpose_candidate"] == purpose_candidate
    assert purpose["purpose_method"] == by_language[language]["landing_page_purpose_method"]
    assert purpose["landing_url"] == manifest["landing_url"]

    expected_descriptions = (
        {
            "xfa:00002": "Corporation's name",
            "xfa:00003": "Taxation year end. 4 digits for year. 2 digits for month and 2 digits for day.",
            "xfa:00004": "Line 106. Amount uppercase A. Total eligible expenditures for R&D made in the current year.",
            "xfa:00005": "Line 121. Amount uppercase B. Refundable current-year credit earned. Amount uppercase A multiplied by 15%.",
            "xfa:00010": "Line 190. Amount D. Total New Brunswick refundable R&D tax credit. Amount uppercase B plus amount C. Enter amount D on line 597 of Schedule 5, Tax Calculation Supplementary, Corporations.",
            "xfa:00011": "Business Number. 9 digits, 2 letters, and 4 digits.",
            "xfa:00012": "Line 700. Amount of New Brunswick R&D tax credit you originally calculated for the property you acquired, or the original user's tax credit where you acquired the property from a non-arm's-length party. Row 1.",
            "xfa:00013": "Line 710. Amount calculated using the New Brunswick R&D tax credit rate on the date of acquisition, or the original user's date of acquisition, on either the proceeds of disposition, if sold in an arm's-length transaction, or the fair market value of the property, in any other case. Row 1.",
            "xfa:00014": "Amount from column 700 or 710, whichever is less. Row 1.",
            "xfa:00024": "Line 700. Amount of New Brunswick R&D tax credit you originally calculated for the property you acquired, or the original user's tax credit where you acquired the property from a non-arm's-length party. Row 5.",
            "xfa:00025": "Line 710. Amount calculated using the New Brunswick R&D tax credit rate on the date of acquisition, or the original user's date of acquisition, on either the proceeds of disposition, if sold in an arm's-length transaction, or the fair market value of the property, in any other case. Row 5.",
            "xfa:00026": "Amount from column 700 or 710, whichever is less. Row 5.",
            "xfa:00057": "Column K. Amount from column I or J, whichever is less. Row 5.",
            "xfa:00058": "Amount L. Subtotal of Column K. Enter Amount L on line O below.",
            "xfa:00063": "Amount Q. Total recapture of New Brunswick R&D tax credit (total of Amounts N, O, and P). Enter amount Q on line 573 of Schedule 5.",
        }
        if language == "en" else
        {
            "xfa:00002": "Raison sociale",
            "xfa:00003": "Numéro d'entreprise. 9 chiffres, 2 lettres, et 4 chiffres.",
            "xfa:00004": "Fin de l'année d'imposition. Année 4 chiffres. Mois 2 chiffres. Jour 2 chiffres.",
            "xfa:00005": "Ligne 106. Montant A majuscule. Dépenses admissibles totales pour la R&D faites dans l'année courante.",
            "xfa:00006": "Ligne 121. Montant B majuscule. Crédit remboursable gagné dans l'année courante. Montant A majuscule multiplié par 15 %.",
            "xfa:00011": "Ligne 190. Montant D. Total du crédit d'impôt remboursable du Nouveau-Brunswick pour la R&D. Montant B majuscule plus montant C. Inscrivez le montant D à la ligne 597 de l'annexe 5, Calcul supplémentaire de l'impôt. Sociétés.",
            "xfa:00012": "Ligne 700. Montant du crédit d'impôt du Nouveau-Brunswick pour la R&D calculé au départ à l'égard du bien que la société a acquis, ou du crédit d'impôt de l'utilisateur initial, si vous avez acquis le bien d'une personne avec lien de dépendance. Rangée 1.",
            "xfa:00013": "Ligne 710. Montant calculé en utilisant le taux du crédit d'impôt du Nouveau-Brunswick pour la R&D à la date d'acquisition, ou à la date d'acquisition de l'utilisateur initial, sur le produit de disposition, si le bien a été vendu lors d'une transaction sans lien de dépendance, ou la juste valeur marchande, dans tous les autres cas. Rangée 1.",
            "xfa:00014": "Le moins élevé des montants indiqués aux colonnes 700 ou 710. Rangée 1.",
            "xfa:00024": "Ligne 700. Montant du crédit d'impôt du Nouveau-Brunswick pour la R&D calculé au départ à l'égard du bien que la société a acquis, ou du crédit d'impôt de l'utilisateur initial, si vous avez acquis le bien d'une personne avec lien de dépendance. Rangée 5.",
            "xfa:00025": "Ligne 710. Montant calculé en utilisant le taux du crédit d'impôt du Nouveau-Brunswick pour la R&D à la date d'acquisition, ou à la date d'acquisition de l'utilisateur initial, sur le produit de disposition, si le bien a été vendu lors d'une transaction sans lien de dépendance, ou la juste valeur marchande, dans tous les autres cas. Rangée 5.",
            "xfa:00026": "Le moins élevé des montants indiqués aux colonnes 700 ou 710. Rangée 5.",
            "xfa:00057": "Colonne K. Le moins élevé des montants aux colonnes I ou J. Rangée 5.",
            "xfa:00058": "Montant L. Total partiel Colonne K. Inscrivez le montant L à la ligne O ci-dessous.",
            "xfa:00063": "Montant Q. Total de la récupération du crédit d'impôt du Nouveau-Brunswick pour la R&D. total des lignes N, O et P. (inscrivez le montant Q à la ligne 573 de l'annexe 5).",
        }
    )
    field_ids = list(expected_descriptions)
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for candidate_id, label in expected_descriptions.items():
        candidate = candidates[candidate_id]
        assert candidate["localization"]["description_candidate"] == label
        expected_type = "text" if candidate_id == "xfa:00002" else "identifier" if candidate_id == (
            "xfa:00011" if language == "en" else "xfa:00003"
        ) else "date" if candidate_id == (
            "xfa:00003" if language == "en" else "xfa:00004"
        ) else "decimal"
        assert candidate["value_type_candidate"] == expected_type
        assert candidate["review_status"] == "review_required"
        widget = candidate["widget_candidates"][0]
        assert widget["display_bbox"]
        assert widget["page_index"] == (
            0 if candidate_id in {
                "xfa:00002", "xfa:00003" if language == "en" else "xfa:00004",
                "xfa:00004" if language == "en" else "xfa:00005",
                "xfa:00005" if language == "en" else "xfa:00006",
                "xfa:00010" if language == "en" else "xfa:00011",
                "xfa:00011" if language == "en" else "xfa:00003",
            } else 1 if candidate_id in {
                "xfa:00012", "xfa:00013", "xfa:00014",
                "xfa:00024", "xfa:00025", "xfa:00026",
            } else 2
        )
        if expected_type == "decimal":
            assert candidate["dataset_status"] == "explicit_no_bind"
            assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"

    request_path = ROOT / f"specs/examples/t2sch360-generic-fill.{language}.json"
    request = json.loads(request_path.read_text(encoding="utf-8"))
    values = request["values"]
    assert set(values) == set(field_ids)
    assert request["template_sha256"] == digest
    field_args = [arg for candidate_id in field_ids for arg in ("--field", candidate_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"t2sch360-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request_path), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule366_tax_calculation_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """Bilingual provincial tax calculation inputs and outputs roundtrip without an LLM."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH366",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    purpose_candidate = by_language[language]["landing_page_purpose_candidate"]
    assert purpose_candidate == manifest["purpose"]
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH366"
    assert description["identity"]["source_language"] == language
    assert description["identity"]["source_title"] == manifest["title"].split(" ", 1)[1]
    purpose = description["landing_evidence"][0]
    assert purpose["purpose_candidate"] == purpose_candidate
    assert purpose["landing_url"] == manifest["landing_url"]

    expected_descriptions = {
        "xfa:00001": "Corporation's name." if language == "en" else "Nom de la société.",
        "xfa:00002": (
            "Business number. 9 digits, 2 letters, and 4 digits."
            if language == "en" else
            "Numéro d'entreprise. 9 chiffres, 2 lettres, et 4 chiffres."
        ),
        "xfa:00003": (
            "Tax year-end. Date. Year 4 digits. Month 2 digits. Day 2 digits."
            if language == "en" else
            "Fin d'année d'imposition. Année 4 chiffres. Mois 2 chiffres. Jour 2 chiffres."
        ),
        "xfa:00005": (
            "Amount 1A. Taxable income for New Brunswick."
            if language == "en" else "Montant 1A. Revenu imposable pour le Nouveau-Brunswick."
        ),
        "xfa:00006": (
            "Amount 1B. Line 400 of the T2 return."
            if language == "en" else "Montant 1B. Ligne 400 de la déclaration T2."
        ),
        "xfa:00007": (
            "Amount 1C. Line 405 of the T2 return."
            if language == "en" else "Montant 1C. Ligne 405 de la déclaration T2."
        ),
        "xfa:00008": (
            "Amount 1D. Line 410 of the T2 return. Instance 1."
            if language == "en" else "Montant 1D. Ligne 410 de la déclaration T2. Cas 1."
        ),
        "xfa:00009": (
            "Amount 1E. Line 415 of the T2 return. Instance 1."
            if language == "en" else "Montant 1E. Ligne 415 de la déclaration T2. Cas 1."
        ),
        "xfa:00010": "Amount 1D. Instance 2." if language == "en" else "Montant 1D. Cas 2.",
        "xfa:00011": "Amount 1E. Instance 2" if language == "en" else "Montant 1E. Cas 2.",
        "xfa:00012": (
            "Amount 1F. Amount 1D multiplied by the result of amount 1E divided by 11,250."
            if language == "en" else
            "Montant 1F. Montant 1D multiplié par le résultat du montant 1E divisé par 11 250."
        ),
        "xfa:00013": "Amount 1D. Instance 3." if language == "en" else "Montant 1D. Cas 3.",
        "xfa:00014": "Amount 1E. Instance 3" if language == "en" else "Montant 1E. Cas 3.",
        "xfa:00015": (
            "Amount 1G. Amount 1D multiplied by the result of amount 1E divided by 90,000."
            if language == "en" else
            "Montant 1G. Montant 1D multiplié par le résultat du montant 1E divisé par 90 000."
        ),
        "xfa:00016": (
            "Amount 1H. Amount 1F or amount 1G, whichever applies."
            if language == "en" else "Montant 1H. Montant 1F ou montant 1G, selon le cas."
        ),
        "xfa:00017": (
            "Amount 1I. Line 515 of the T2 return."
            if language == "en" else "Montant 1I. Ligne 515 de la déclaration T2."
        ),
        "xfa:00018": (
            "Amount 1J. Subtotal. Amount 1D minus amount 1H minus amount 1I. Instance 1."
            if language == "en" else
            "Montant 1J. Total partiel. Montant 1D moins montant 1H moins montant 1I. Cas 1."
        ),
        "xfa:00020": (
            "Amount 1K. Amount 1B, 1C, or 1J, whichever is the least. Instance 1."
            if language == "en" else
            "Montant 1K. Inscrivez le moins élevé des montants 1B, 1C ou 1J. Cas 1."
        ),
        "xfa:00021": "Amount 1K. Instance 2." if language == "en" else "Montant 1K. Cas 2.",
        "xfa:00023": (
            "Taxable income for New Brunswick."
            if language == "en" else "Revenu imposable pour le Nouveau-Brunswick."
        ),
        "xfa:00025": (
            "Taxable income for all provinces."
            if language == "en" else "Revenu imposable pour toutes les provinces."
        ),
        "xfa:00026": (
            "Amount 1L. Income eligible for the New Brunswick lower tax rate. Amount 1K multiplied by the result of taxable income for New Brunswick divided by taxable income for all provinces. Instance 1."
            if language == "en" else
            "Montant 1L. Revenu admissible au taux d'imposition inférieur du Nouveau-Brunswick. Montant 1K multiplié par le résultat de revenu imposable pour le Nouveau-Brunswick divisé par revenu imposable pour toutes les provinces. Cas 1."
        ),
        "xfa:00027": (
            "Amount 1M. Income subject to New Brunswick higher tax rate. Amount 1A minus amount 1L. Instance 1."
            if language == "en" else
            "Montant 1M. Revenu assujetti au taux d'imposition supérieur du Nouveau-Brunswick. Montant 1A moins montant 1L."
        ),
        "xfa:00029": (
            "Amount 2A. New Brunswick tax at lower rate. Amount 1L multiplied by 2.5%."
            if language == "en" else
            "Montant 2A. Impôt au taux inférieur du Nouveau-Brunswick. Montant 1L multiplié par 2,5 %."
        ),
        "xfa:00031": (
            "Amount 2B. New Brunswick tax at the higher rate. Amount 1M multiplied by 14%."
            if language == "en" else
            "Montant 2B. Impôt au taux supérieur du Nouveau-Brunswick. Montant 1M multiplié par 14 %."
        ),
        "xfa:00033": (
            "Amount 2C. New Brunswick tax before credits. Amount 2A plus amount 2B."
            if language == "en" else
            "Montant 2C. Impôt du Nouveau-Brunswick avant les crédits. Montant 2A plus montant 2B."
        ),
    }
    expected_types = {field_id: "decimal" for field_id in expected_descriptions}
    expected_types.update({"xfa:00001": "text", "xfa:00002": "identifier", "xfa:00003": "date"})
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, label in expected_descriptions.items():
        candidate = candidates[field_id]
        assert candidate["localization"]["description_candidate"] == label
        assert candidate["value_type_candidate"] == expected_types[field_id]
        assert candidate["review_status"] == "review_required"
        widget = candidate["widget_candidates"][0]
        assert widget["page_index"] == 0
        assert widget["display_bbox"]
        assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"
        if field_id in {"xfa:00008", "xfa:00009", "xfa:00010", "xfa:00011", "xfa:00012",
                        "xfa:00013", "xfa:00014", "xfa:00015", "xfa:00016", "xfa:00017",
                        "xfa:00018"}:
            assert candidate["dataset_status"] == "explicit_no_bind"

    request_path = ROOT / f"specs/examples/t2sch366-generic-fill.{language}.json"
    request = json.loads(request_path.read_text(encoding="utf-8"))
    values = request["values"]
    assert set(values) == set(expected_descriptions)
    assert request["template_sha256"] == digest
    field_args = [arg for field_id in values for arg in ("--field", field_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"t2sch366-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request_path), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule367_credit_carryback_and_balance_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """Two-page investment-credit carryback and carryforward balances roundtrip."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH367",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    purpose_candidate = by_language[language]["landing_page_purpose_candidate"]
    assert purpose_candidate.startswith(
        "Use this schedule to claim a New Brunswick Small Business Investor Tax Credit"
        if language == "en" else
        "Utilisez cette annexe pour demander un crédit d'impôt du Nouveau-Brunswick"
    )
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH367"
    assert description["identity"]["source_language"] == language
    assert description["identity"]["source_title"] == manifest["title"].split(" ", 1)[1]
    purpose = description["landing_evidence"][0]
    assert purpose["purpose_candidate"] == purpose_candidate
    assert purpose["purpose_method"] == "pdf-first-page-purpose-bullet-v1"
    assert purpose["landing_url"] == manifest["landing_url"]

    selected = {
        "xfa:00002": "text", "xfa:00003": "identifier", "xfa:00004": "date",
        "xfa:00005": "decimal", "xfa:00008": "decimal", "xfa:00010": "decimal",
        "xfa:00011": "decimal", "xfa:00012": "decimal", "xfa:00013": "decimal",
        "xfa:00015": "decimal", "xfa:00016": "date", "xfa:00017": "decimal",
        "xfa:00020": "date", "xfa:00021": "decimal", "xfa:00022": "decimal",
        "xfa:00023": "date", "xfa:00024": "decimal", "xfa:00037": "date",
        "xfa:00038": "decimal", "xfa:00039": "decimal",
    }
    expected_labels = {
        "xfa:00002": ("Corporation's name.", "Nom de la société."),
        "xfa:00003": (
            "Business number. 9 digits, 2 letters, and 4 digits.",
            "Numéro d'entreprise. 9 chiffres, 2 lettres, et 4 chiffres.",
        ),
        "xfa:00005": (
            "Line 100. Amount A. Total credit earned in the current tax year, total of all credit amounts from NB–SBITC–1 certificates received for the tax year, cannot exceed $75, 000.",
            "Ligne 100. Montant A. Total du crédit gagné dans l'année courante,montant total du crédit indiqué sur les certificats NB–SBITC–1 reçus pour l'année d'imposition, ne peut pas dépasser 75 000 $.",
        ),
        "xfa:00011": (
            "Line 150. Amount lowercase c. Credit claimed in the current tax year. The least of amount C, $75,000 and New Brunswick income tax otherwise payable. Enter amount lower case c on line 578 of Schedule 5, Tax Calculation Supplementary – Corporations.",
            "Ligne 150. Montant c minuscule. Crédit demandé dans l'année d'imposition courante. Le moins élevé des montants suivants : montant C, 75 000 $ ou l'impôt sur le revenu du Nouveau-Brunswick autrement payable. Inscrivez le montant c minuscule à la ligne 578 de l'annexe 5, Calcul supplémentaire de l'impôt – Sociétés.",
        ),
        "xfa:00016": (
            "Tax year in which to apply the credit. First previous tax year ending on: Year 4 digits, Month 2 digits, Day 2 digits.",
            "Année d'imposition dans laquelle vous voulez appliquer le crédit. Première année d'imposition précédente se terminant le : Année 4 chiffres, Mois 2 chiffres, Jour 2 chiffres.",
        ),
        "xfa:00022": (
            "Total amount to be applied. Enter on line lowercase d in Part 1.",
            "Montant total à appliquer. Inscrivez-le à la ligne d de la section 1.",
        ),
        "xfa:00023": (
            "Year of origin. 7th previous tax year ending on, Year 4 digits, Month 2 digits, Day 2 digits.",
            "Année d'origine. Septième année d'imposition précédente se terminant le : Année 4 chiffres, Mois 2 chiffres, Jour 2 chiffres.",
        ),
        "xfa:00024": (
            "Credit available for carryforward. 7th previous tax year.",
            "Crédit disponible pour reporter à une année suivante. Septième année d'imposition précédente.",
        ),
        "xfa:00037": (
            "Year of origin. Current tax year ending on, Year 4 digits, Month 2 digits, Day 2 digits.",
            "Année d'origine. Année d'imposition courante se terminant le : Année 4 chiffres, Mois 2 chiffres, Jour 2 chiffres.",
        ),
        "xfa:00039": (
            "Total credit available for carryforward.",
            "Total du crédit disponible à reporter à une année suivante.",
        ),
    }
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, expected_type in selected.items():
        candidate = candidates[field_id]
        assert candidate["value_type_candidate"] == expected_type
        assert candidate["review_status"] == "review_required"
        assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"
        widget = candidate["widget_candidates"][0]
        assert widget["page_index"] == (1 if int(field_id[-5:]) >= 23 else 0)
        assert widget["display_bbox"]
        if expected_type == "decimal":
            assert candidate["dataset_status"] == "explicit_no_bind"
    for field_id, labels in expected_labels.items():
        assert candidates[field_id]["localization"]["description_candidate"] == labels[
            0 if language == "en" else 1
        ]

    request_path = ROOT / f"specs/examples/t2sch367-generic-fill.{language}.json"
    request = json.loads(request_path.read_text(encoding="utf-8"))
    values = request["values"]
    assert set(values) == set(selected)
    assert request["template_sha256"] == digest
    field_args = [arg for field_id in values for arg in ("--field", field_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"t2sch367-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request_path), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule380_three_page_rd_credit_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """Three-page R&D credit, carryback, 20-year table, and refundable credit roundtrip."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH380",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    purpose_candidate = by_language[language]["landing_page_purpose_candidate"]
    assert purpose_candidate == manifest["purpose"]
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH380"
    assert description["identity"]["source_language"] == language
    assert description["identity"]["source_title"] == manifest["title"].split(" ", 1)[1]
    purpose = description["landing_evidence"][0]
    assert purpose["purpose_candidate"] == purpose_candidate
    assert purpose["landing_url"] == manifest["landing_url"]

    selected = {
        "xfa:00001": "text", "xfa:00002": "identifier", "xfa:00003": "date",
        "xfa:00004": "decimal", "xfa:00005": "decimal", "xfa:00006": "decimal",
        "xfa:00007": "decimal", "xfa:00011": "decimal", "xfa:00013": "decimal",
        "xfa:00014": "decimal", "xfa:00019": "decimal", "xfa:00022": "decimal",
        "xfa:00024": "decimal", "xfa:00028": "decimal", "xfa:00029": "decimal",
        "xfa:00031": "decimal", "xfa:00032": "decimal", "xfa:00034": "decimal",
        "xfa:00037": "decimal", "xfa:00040": "date", "xfa:00041": "decimal",
        "xfa:00044": "date", "xfa:00045": "decimal", "xfa:00046": "decimal",
        "xfa:00047": "text", "xfa:00048": "decimal", "xfa:00085": "text",
        "xfa:00086": "decimal", "xfa:00087": "decimal", "xfa:00089": "decimal",
        "xfa:00091": "decimal", "xfa:00096": "decimal", "xfa:00103": "decimal",
    }
    expected_labels = {
        "xfa:00001": ("Corporation's name.", "Nom de la société."),
        "xfa:00004": (
            "Line 107. Total eligible expenditures incurred in the current tax year.",
            "Ligne 107. Total des dépenses admissibles engagées dans l'année d'imposition courante.",
        ),
        "xfa:00007": (
            "Amount A. Summary of total eligible expenditures incurred in the current tax year. Line 109 plus line 117. Amount A cannot exceed the amount on line 107. Instance 1.",
            "Montant A. Sommaire des dépenses admissibles engagées dans l'année d'imposition courante. Ligne 109 plus ligne 117. Le montant A ne peut pas excéder le montant de la ligne 107. Cas 1.",
        ),
        "xfa:00011": (
            "Amount B. Credit at the end of the previous tax year.",
            "Montant B. Crédit à la fin de l'année d'imposition précédente.",
        ),
        "xfa:00019": (
            "Line 123. Repayments for assistance related to an expenditure made before April 12, 2017 multiplied by 20%.",
            "Ligne 123. Remboursements d'aide qui ont trait à une dépense faite avant le 12 avril 2017 multipliés par 20 %.",
        ),
        "xfa:00022": (
            "Line 124. Repayments for assistance related to an expenditure made after April 11, 2017 multiplied by 15%.",
            "Ligne 124. Remboursements d'aide qui ont trait à une dépense faite après le 11 avril 2017 multipliés par 15 %.",
        ),
        "xfa:00024": (
            "Line 126. Line 107 in Part 1 multiplied by 15%.",
            "Ligne 126. Ligne 107 de la section 1 multipliée par 15 %.",
        ),
        "xfa:00028": (
            "Line 150. Credit renounced.",
            "Ligne 150. Crédit ayant fait l'objet d'une renonciation.",
        ),
        "xfa:00037": (
            "Line 200. Closing balance. Total credit available for carryforward. Amount E minus amount G.",
            "Ligne 200. Solde de fermeture. Total du crédit disponible à reporter aux années suivantes. Le montant E moins le montant G.",
        ),
        "xfa:00040": (
            "First previous tax year. Year 4 digits, Month 2 digits, Day 2 digits.",
            "Première année d'imposition précédente. Année 4 chiffres, Mois 2 chiffres, Jour 2 chiffres.",
        ),
        "xfa:00046": (
            "Total credit to be applied. Enter the total at amount F in Part 2.",
            "Total du crédit à appliquer. Inscrivez le total au montant F de la section 2.",
        ),
        "xfa:00047": (
            "Year of origin. Earliest year first. Year 4 digits, Month 2 digits, Day 2 digits. Row 1.",
            "Année d'origine. La plus récente d'abord. Année 4 chiffres, Mois 2 chiffres, Jour 2 chiffres. Rangée 1.",
        ),
        "xfa:00085": (
            "Year of origin. Earliest year first. Year 4 digits, Month 2 digits, Day 2 digits. Row 20.",
            "Année d'origine. La plus récente d'abord. Année 4 chiffres, Mois 2 chiffres, Jour 2 chiffres. Rangée 20.",
        ),
        "xfa:00087": (
            "Total credit available for carryforward. Equals line 200 in Part 2.",
            "Total du crédit disponible à reporter aux années suivantes. Égale à la ligne 200 de la section 2.",
        ),
        "xfa:00089": (
            "Line 206. Line 109 in Part 1 multiplied by 15%.",
            "Ligne 206. Ligne 109 de la section 1 multipliée par 15 %.",
        ),
        "xfa:00091": (
            "Line 216. Line 117 in Part 1 multiplied by 7.5%.",
            "Ligne 216. Ligne 117 de la section 1 multipliée par 7,5 %.",
        ),
        "xfa:00103": (
            "Amount M. Refundable Manitoba R&D tax credit. Amount H, K, or L, whichever is the least. Enter on line 180 in Part 2.",
            "Montant M. Crédit d'impôt remboursable du Manitoba pour la R&D. Le montant le moins élevé des montants H, K, ou L. Inscrivez ce montant à la ligne 180 de la section 2.",
        ),
    }
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, expected_type in selected.items():
        candidate = candidates[field_id]
        assert candidate["value_type_candidate"] == expected_type
        assert candidate["review_status"] == "review_required"
        assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"
        widget = candidate["widget_candidates"][0]
        assert widget["page_index"] == (
            0 if int(field_id[-5:]) <= 7 else
            1 if int(field_id[-5:]) <= 37 else 2
        )
        assert widget["display_bbox"]
        if expected_type == "decimal":
            assert candidate["dataset_status"] == "explicit_no_bind"
    for field_id, labels in expected_labels.items():
        assert candidates[field_id]["localization"]["description_candidate"] == labels[
            0 if language == "en" else 1
        ]

    request_path = ROOT / f"specs/examples/t2sch380-generic-fill.{language}.json"
    request = json.loads(request_path.read_text(encoding="utf-8"))
    values = request["values"]
    assert set(values) == set(selected)
    assert request["template_sha256"] == digest
    field_args = [arg for field_id in values for arg in ("--field", field_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"t2sch380-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request_path), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule28_association_election_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """One-page association election: identity, dates, and repeated corporation rows."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, _ = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH28",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH28"
    assert description["identity"]["source_language"] == language
    assert description["identity"]["source_title"] == manifest["title"].split(" ", 1)[1]

    selected = {
        "xfa:00005": "text",
        "xfa:00006": "identifier",
        "xfa:00007": "date",
        "xfa:00008": "text",
        "xfa:00009": "identifier",
        "xfa:00036": "text",
        "xfa:00037": "identifier",
    }
    expected_labels = {
        "xfa:00005": (
            "Line 030. Name of the third corporation.",
            "Ligne 030. Nom de la tierce société.",
        ),
        "xfa:00006": (
            "Line 040. Business Number. 9 digits. 2 letters. 4 digits.",
            "Numéro d'entreprise. 9 chiffres, 2 lettres et 4 chiffres.",
        ),
        "xfa:00007": (
            "Line 050. Tax year-end. Year 4 digits. Month 2 digits. Day 2 digits.",
            "Ligne 050. Fin de l'année d'imposition. Année 4 chiffres. Mois 2 chiffres. Jour 2 chiffres.",
        ),
        "xfa:00008": (
            "Line 100. Name of each corporation that would, but for this election, be deemed to be associated with each other. Row 1.",
            "Ligne 100. Nom de toutes les sociétés qui seraient réputées associées les unes aux autres si ce n'était du présent choix. Rangée 1.",
        ),
        "xfa:00009": (
            'Line 200. Business Number, if a corporation is not registered, enter "NR". 9 digits. 2 letters. 4 digits. Row 1.',
            "Ligne 200. Numéro d'entreprise, si une société n'est pas enregistrée, enter « PE ». Rangée 1.",
        ),
    }
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, expected_type in selected.items():
        candidate = candidates[field_id]
        assert candidate["value_type_candidate"] == expected_type
        assert candidate["review_status"] == "review_required"
        assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"
        assert candidate["widget_candidates"][0]["display_bbox"]
    for field_id, labels in expected_labels.items():
        assert candidates[field_id]["localization"]["description_candidate"] == labels[
            0 if language == "en" else 1
        ]
    for field_id in ("xfa:00036", "xfa:00037"):
        assert candidates[field_id]["localization"]["description_candidate"].endswith(
            "Row 15." if language == "en" else "Rangée 15."
        )
    row_business_numbers = [f"xfa:{index:05d}" for index in range(9, 38, 2)]
    assert all(candidates[field_id]["value_type_candidate"] == "identifier"
               for field_id in row_business_numbers)

    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    all_read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    all_result = json.loads(all_read.stdout)
    validate_contract(runtime_schema, all_result)
    assert len(all_result["fields"]) == len(candidates) == 38
    assert {field["candidate_id"] for field in all_result["fields"]} == set(candidates)
    assert all_result["status"] == "partial"

    values = {
        "xfa:00005": "Example Third Corporation",
        "xfa:00006": "000123456RC0001",
        "xfa:00007": "2025-12-31",
        "xfa:00008": "Associated Example Ltd.",
        "xfa:00009": "NR",
        "xfa:00036": "Final Association Ltd.",
        "xfa:00037": "000000123RC0001",
    }
    request = tmp_path / f"t2sch28-{language}-fill.json"
    request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest, "values": values,
    }), encoding="utf-8")
    output = tmp_path / f"t2sch28-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    assert all(field["evidence"][0]["bbox"] for field in fill_result["written"])

    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest,
         *(argument for field_id in values for argument in ("--field", field_id))],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule309_certificate_rows_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """Read every row and roundtrip certificate IDs plus amounts at both table ends."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, _ = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH309",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    document = describe_intake(database, sha256=digest)["documents"][0]
    assert document["identity"]["source_form_id"] == "T2SCH309"
    assert document["identity"]["source_language"] == language
    assert document["identity"]["source_title"] == manifest["title"].split(" ", 1)[1]
    candidates = {field["candidate_id"]: field for field in document["field_candidates"]}
    assert len(candidates) == 46

    selected = {
        "xfa:00002": "text", "xfa:00003": "identifier", "xfa:00004": "date",
        "xfa:00005": "identifier", "xfa:00006": "decimal",
        "xfa:00043": "identifier", "xfa:00044": "decimal",
    }
    for field_id, value_type in selected.items():
        field = candidates[field_id]
        assert field["value_type_candidate"] == value_type
        assert field["review_status"] == "review_required"
        assert field["pdf_binding_status"] == "unique_widget_path_candidate"
        assert field["widget_candidates"][0]["display_bbox"]
    certificate_labels = {
        "xfa:00005": (
            "Certificate number (row 1)" if language == "en"
            else "Numéro de certificat (rangée 1)"
        ),
        "xfa:00043": (
            "Certificate number (row 20)" if language == "en"
            else "Numéro de certificat (rangée 20)"
        ),
    }
    for field_id, label in certificate_labels.items():
        assert candidates[field_id]["localization"]["description_candidate"] == label
        assert candidates[field_id]["value_type_method"] == "xfa_certificate_number_label_v1"
    assert all(candidates[f"xfa:{index:05d}"]["value_type_candidate"] == "identifier"
               for index in range(5, 44, 2))

    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    all_read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    all_result = json.loads(all_read.stdout)
    validate_contract(runtime_schema, all_result)
    assert len(all_result["fields"]) == len(candidates)
    assert {field["candidate_id"] for field in all_result["fields"]} == set(candidates)
    selected_blank = {field["candidate_id"]: field for field in all_result["fields"]
                      if field["candidate_id"] in selected}
    assert all(field["value_status"] == "blank" for field in selected_blank.values())

    values = {
        "xfa:00002": "Example Corporation",
        "xfa:00003": "000123456RC0001",
        "xfa:00004": "2025-12-31",
        "xfa:00005": "0000000001",
        "xfa:00006": "1250.75",
        "xfa:00043": "0000000020",
        "xfa:00044": "8750.25",
    }
    request = tmp_path / f"t2sch309-{language}-fill.json"
    request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest, "values": values,
    }), encoding="utf-8")
    output = tmp_path / f"t2sch309-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values

    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest,
         *(argument for field_id in values for argument in ("--field", field_id))],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule322_pei_tax_calculation_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """Current PEI schedule: identify every XFA candidate and roundtrip prorating inputs."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, _ = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH322",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    document = describe_intake(database, sha256=digest)["documents"][0]
    assert document["identity"]["source_form_id"] == "T2SCH322"
    assert document["identity"]["source_language"] == language
    assert document["identity"]["source_title"] == manifest["title"].split(" ", 1)[1]
    candidates = {field["candidate_id"]: field for field in document["field_candidates"]}
    assert len(candidates) == 91

    selected = {
        "xfa:00001": "text", "xfa:00002": "identifier", "xfa:00003": "date",
        "xfa:00005": "decimal", "xfa:00079": "integer",
        "xfa:00088": "decimal",
    }
    for field_id, value_type in selected.items():
        field = candidates[field_id]
        assert field["value_type_candidate"] == value_type
        assert field["review_status"] == "review_required"
        assert field["pdf_binding_status"] == "unique_widget_path_candidate"
        assert field["widget_candidates"][0]["display_bbox"]
    assert candidates["xfa:00079"]["value_type_method"] == "xfa_count_label_v1"
    assert all(candidates[f"xfa:{index:05d}"]["value_type_candidate"] == "integer"
               for index in (68, 69, 72, 73, 78, 79, 82, 83))

    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    all_read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    all_result = json.loads(all_read.stdout)
    validate_contract(runtime_schema, all_result)
    assert all_result["status"] == "partial"
    assert len(all_result["fields"]) == len(candidates)
    assert {field["candidate_id"] for field in all_result["fields"]} == set(candidates)
    assert all(field["value_status"] == "blank"
               for field in all_result["fields"] if field["candidate_id"] in selected)

    values = {
        "xfa:00001": "Prince Edward Example Ltd.",
        "xfa:00002": "000123456RC0001",
        "xfa:00003": "2025-06-30",
        "xfa:00005": "250000.00",
        "xfa:00079": "365",
        "xfa:00088": "37500.00",
    }
    request = tmp_path / f"t2sch322-{language}-fill.json"
    request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest, "values": values,
    }), encoding="utf-8")
    output = tmp_path / f"t2sch322-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    assert all(field["evidence"][0]["bbox"] for field in fill_result["written"])

    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest,
         *(argument for field_id in values for argument in ("--field", field_id))],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule310_investment_credit_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """PDF-only intake recovers purpose and roundtrips a four-row credit schedule."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH310",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    purpose = {
        "en": "To claim the Newfoundland and Labrador manufacturing and processing investment tax credit, file a completed copy of this schedule with your T2 Corporation Income Tax Return.",
        "fr": "Pour demander le crédit d'impôt à l'investissement de Terre-Neuve-et-Labrador pour la fabrication et la transformation, joignez une copie dûment remplie de cette annexe à votre déclaration de revenus des sociétés T2.",
    }[language]
    assert manifest["purpose"] == ""
    assert by_language[language]["landing_page_purpose_candidate"] == purpose
    assert by_language[language]["landing_page_purpose_method"] == "pdf-first-page-purpose-bullet-v1"

    document = describe_intake(database, sha256=digest)["documents"][0]
    assert document["identity"]["source_form_id"] == "T2SCH310"
    assert document["identity"]["source_language"] == language
    assert document["landing_evidence"][0]["purpose_candidate"] == purpose
    candidates = {field["candidate_id"]: field for field in document["field_candidates"]}
    assert len(candidates) == 100

    selected = {
        "xfa:00001": "text", "xfa:00002": "identifier", "xfa:00003": "date",
        "xfa:00006": "text", "xfa:00007": "text", "xfa:00008": "date",
        "xfa:00009": "decimal", "xfa:00018": "text", "xfa:00019": "text",
        "xfa:00020": "date", "xfa:00021": "decimal", "xfa:00022": "decimal",
        "xfa:00040": "decimal",
    }
    for field_id, value_type in selected.items():
        field = candidates[field_id]
        assert field["value_type_candidate"] == value_type
        assert field["review_status"] == "review_required"
        assert field["pdf_binding_status"] == "unique_widget_path_candidate"
        assert field["widget_candidates"][0]["display_bbox"]

    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    all_read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    all_result = json.loads(all_read.stdout)
    validate_contract(runtime_schema, all_result)
    assert all_result["status"] == "partial"
    assert len(all_result["fields"]) == len(candidates)
    assert {field["candidate_id"] for field in all_result["fields"]} == set(candidates)
    assert all(field["value_status"] == "blank"
               for field in all_result["fields"] if field["candidate_id"] in selected)

    values = {
        "xfa:00001": "Labrador Manufacturing Example Ltd.",
        "xfa:00002": "000123456RC0001",
        "xfa:00003": "2025-12-31",
        "xfa:00006": "43",
        "xfa:00007": "Eligible equipment row one",
        "xfa:00008": "2025-02-14",
        "xfa:00009": "125000.00",
        "xfa:00018": "53",
        "xfa:00019": "Eligible equipment row four",
        "xfa:00020": "2025-10-01",
        "xfa:00021": "75000.00",
        "xfa:00022": "200000.00",
        "xfa:00040": "12000.00",
    }
    request = tmp_path / f"t2sch310-{language}-fill.json"
    request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest, "values": values,
    }), encoding="utf-8")
    output = tmp_path / f"t2sch310-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    assert all(field["evidence"][0]["bbox"] for field in fill_result["written"])

    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest,
         *(argument for field_id in values for argument in ("--field", field_id))],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule572_calculated_credit_amounts_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """Roundtrip every writable candidate and keep calculated outputs monetary."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH572",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    initial_document = describe_intake(database, sha256=digest)["documents"][0]
    initial_transfer = next(
        rule for rule in initial_document["pdf_rule_candidates"]
        if "line 106" in rule["text"].casefold() or "ligne 106" in rule["text"].casefold()
    )
    initial_relation = initial_transfer["field_relation_candidates"][0]
    assert initial_relation["destination_form_id_candidates"] == ["T2SCH5"]
    assert initial_relation["cross_document_target_status"] == "target_not_ingested"
    assert initial_relation["cross_document_field_match_candidates"] == []
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT count(*) FROM intake_pdf_rule_cross_document_field_matches "
            "WHERE source_sha256=?", (digest,),
        ).fetchone() == (0,)

    # Add the explicitly named destination form to the same intake database.
    # Cross-document matches remain review-only even when exact printed lines
    # and language agree.
    for target_language, suffix in (("en", "e"), ("fr", "f")):
        target_pdf = ROOT / f"data/sources/t2-schedules/t2sch5-fill-25{suffix}.pdf"
        ingest_unclassified_pdf(
            target_pdf, database, source_form_id="T2SCH5", source_language=target_language,
        )
    purpose = by_language[language]["landing_page_purpose_candidate"]
    assert purpose
    described = describe_intake(database, sha256=digest)
    intake_schema = json.loads((ROOT / "cra_forms/schemas/generic-intake-result.schema.json").read_text())
    Draft202012Validator(intake_schema).validate(described)
    with sqlite3.connect(database) as db:
        stored_matches = db.execute(
            "SELECT target_form_id_candidate,printed_identifier,match_method,review_status,target_status "
            "FROM intake_pdf_rule_cross_document_field_matches WHERE source_sha256=?",
            (digest,),
        ).fetchall()
        assert stored_matches == [(
            "T2SCH5", "474", "explicit_schedule_and_exact_line_v1",
            "review_required", "unresolved",
        )]
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    document = described["documents"][0]
    assert document["identity"]["source_form_id"] == "T2SCH572"
    assert document["identity"]["source_language"] == language
    assert document["landing_evidence"][0]["purpose_candidate"] == purpose
    written_rules = document["pdf_rule_candidates"]
    assert len(written_rules) == (10 if language == "en" else 11)
    assert all(rule["language"] == language
               and rule["review_status"] == "review_required"
               and rule["logic_status"] == "text_only"
               and rule["text"].strip()
               and rule["source_spans"]
               and rule["bbox"]
               and all(span["bbox"] and span["extraction_method"] == "embedded_text"
                       for span in rule["source_spans"])
               for rule in written_rules)
    bilingual_rules = suggest_bilingual_pdf_rule_pairs(
        database, manifests["en"]["sha256"], manifests["fr"]["sha256"],
    )
    schedule5_rule_pair = next(
        pair for pair in bilingual_rules["pairs"]
        if any(reference["identifiers"] == ["106"]
               for reference in pair["reference_signature"])
        and any(reference["identifiers"] == ["474"]
                for reference in pair["reference_signature"])
    )
    assert schedule5_rule_pair["review_status"] == "review_required"
    assert schedule5_rule_pair["logic_status"] == "text_only"
    assert schedule5_rule_pair["semantic_equivalence"] is False
    assert "line 106" in schedule5_rule_pair["english"]["text"].casefold()
    assert "ligne 106" in schedule5_rule_pair["french"]["text"].casefold()
    rule_text = "\n".join(rule["text"] for rule in written_rules)
    filing_instruction = {
        "en": "file this schedule with your T2 Corporation Income Tax Return",
        "fr": "joignez-la à votre T2 – Déclaration de revenus des sociétés",
    }[language]
    schedule5_transfer = {
        "en": "Enter the amount from line 106 on line 474 of Schedule 5",
        "fr": "Inscrivez le montant de la ligne 106 à la ligne 474 de l'annexe 5",
    }[language]
    assert filing_instruction.casefold() in rule_text.casefold()
    assert schedule5_transfer.casefold() in rule_text.casefold()
    candidates = {field["candidate_id"]: field for field in document["field_candidates"]}
    assert len(candidates) == (158 if language == "en" else 157)
    external_transfer = next(rule for rule in written_rules
                             if "line 106" in rule["text"].casefold()
                             or "ligne 106" in rule["text"].casefold())
    external_relation = external_transfer["field_relation_candidates"][0]
    assert external_relation["relation_candidate"] == "source_to_destination"
    assert external_relation["source_identifiers"] == ["106"]
    assert external_relation["destination_identifiers"] == ["474"]
    assert external_relation["source_field_candidate_ids"]
    assert external_relation["destination_field_candidate_ids"] == []
    assert external_relation["resolution_status"] == "unresolved"
    assert external_relation["destination_form_id_candidates"] == ["T2SCH5"]
    assert external_relation["cross_document_target_status"] == "field_candidates_found"
    external_matches = external_relation["cross_document_field_match_candidates"]
    assert len(external_matches) == 1
    assert external_matches[0]["target_form_id_candidate"] == "T2SCH5"
    assert external_matches[0]["printed_identifier"] == "474"
    assert external_matches[0]["target_sha256"] == hashlib.sha256(
        (ROOT / f"data/sources/t2-schedules/t2sch5-fill-25{'e' if language == 'en' else 'f'}.pdf").read_bytes()
    ).hexdigest()
    assert external_matches[0]["review_status"] == "review_required"
    assert external_matches[0]["target_status"] == "unresolved"
    assert all(candidates[field_id]["printed_identifier"] == "106"
               for field_id in external_relation["source_field_candidate_ids"])
    same_form_transfer = next(rule for rule in written_rules
                              if "line 330" in rule["text"].casefold()
                              or "ligne 330" in rule["text"].casefold())
    same_form_relation = same_form_transfer["field_relation_candidates"][0]
    assert same_form_relation["relation_candidate"] == "source_to_destination"
    assert same_form_relation["source_identifiers"] == ["330"]
    assert same_form_relation["destination_identifiers"] == ["440"]
    assert same_form_relation["source_field_candidate_ids"]
    assert same_form_relation["destination_field_candidate_ids"]
    assert same_form_relation["resolution_status"] == "unresolved"
    assert all(candidates[field_id]["printed_identifier"] == printed_identifier
               for field_ids, printed_identifier in (
                   (same_form_relation["source_field_candidate_ids"], "330"),
                   (same_form_relation["destination_field_candidate_ids"], "440"),
               ) for field_id in field_ids)
    if language == "en":
        monkeypatch.setattr(
            generic_intake_module, "INTAKE_EXTRACTOR_VERSION", "cross-document-refresh-test",
        )
        ingest_unclassified_pdf(
            ROOT / "data/sources/t2-schedules/t2sch5-fill-25e.pdf", database,
            source_form_id="T2SCH5", source_language="en",
        )
        with sqlite3.connect(database) as db:
            assert db.execute(
                "SELECT count(*) FROM intake_pdf_rule_cross_document_field_matches "
                "WHERE target_sha256=?", (external_matches[0]["target_sha256"],),
            ).fetchone() == (0,)
        describe_intake(database, sha256=digest)
        with sqlite3.connect(database) as db:
            assert db.execute(
                "SELECT count(*) FROM intake_pdf_rule_cross_document_field_matches "
                "WHERE source_sha256=? AND printed_identifier='474'", (digest,),
            ).fetchone() == (1,)
    assert all(field["localization"]["language"] == language
               and field["localization"]["description_candidate"]
               and field["widget_candidates"]
               and all(widget["display_bbox"] and widget["pdf_user_bbox"]
                       for widget in field["widget_candidates"])
               for field in candidates.values())
    assert sum(field["value_type_candidate"] != "unknown"
               for field in candidates.values()) == (152 if language == "en" else 151)
    assert sum(bool(field["localization"]["fill_instruction_candidate"])
               for field in candidates.values()) == 27

    calculated_amount_ids = {
        "en": ("xfa:00075", "xfa:00078"),
        "fr": ("xfa:00074", "xfa:00077"),
    }[language]
    selected = {
        "xfa:00001": "text", "xfa:00002": "identifier", "xfa:00003": "date",
        calculated_amount_ids[0]: "decimal", calculated_amount_ids[1]: "decimal",
    }
    for field_id, value_type in selected.items():
        field = candidates[field_id]
        assert field["value_type_candidate"] == value_type
        assert field["review_status"] == "review_required"
        assert field["pdf_binding_status"] == "unique_widget_path_candidate"
        assert field["widget_candidates"][0]["display_bbox"]
    assert all(candidates[field_id]["value_type_method"] == "xfa_calculated_line_amount_v1"
               for field_id in calculated_amount_ids)
    assert "125" in candidates[calculated_amount_ids[0]]["localization"]["description_candidate"]
    assert "130" in candidates[calculated_amount_ids[1]]["localization"]["description_candidate"]

    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    all_read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    all_result = json.loads(all_read.stdout)
    validate_contract(runtime_schema, all_result)
    assert all_result["status"] == "partial"
    assert len(all_result["fields"]) == len(candidates)
    assert {field["candidate_id"] for field in all_result["fields"]} == set(candidates)
    assert all(field["value_status"] == "blank"
               for field in all_result["fields"] if field["candidate_id"] in selected)
    unsupported = [field for field in all_result["fields"]
                   if field["value_status"] == "unsupported"]
    # Six no-UI clear-data/note controls remain unsupported. The two repeated
    # day-count operands now resolve through their exact indexed native fields.
    assert len(unsupported) == 6
    assert {issue["candidate_id"] for issue in all_result["issues"]} >= {
        field["candidate_id"] for field in unsupported
    }
    fallback_labels = {
        "en": ("Business number of associated corporation", "Expenditure limit allocated"),
        "fr": ("Numéro d'entreprise de la société associée", "Limite de dépenses attribuée"),
    }[language]
    native_fallback_fields = [
        field for field in all_result["fields"]
        if field["value_source_method"] == "native_pdf_value_v1"
        and any(label in field["description_candidate"] for label in fallback_labels)
    ]
    assert len(native_fallback_fields) == 20
    assert all(field["binding_status_candidate"] == "native_candidate"
               for field in native_fallback_fields)
    day_count_ids = {
        "en": ("xfa:00074", "xfa:00077"),
        "fr": ("xfa:00073", "xfa:00076"),
    }[language]
    day_count_fields = [next(field for field in all_result["fields"]
                             if field["candidate_id"] == candidate_id)
                        for candidate_id in day_count_ids]
    assert all(field["value_status"] == "blank"
               and field["value_type_candidate"] == "integer"
               and field["value_source_method"] == "native_pdf_value_v1"
               and field["binding_status_candidate"] == "native_candidate"
               and field["evidence"][0]["bbox"]
               for field in day_count_fields)
    zero_amount_field = next(field for field in all_result["fields"]
                             if field["candidate_id"] == calculated_amount_ids[0])
    assert zero_amount_field["value_status"] == "blank"
    assert zero_amount_field["value_type_candidate"] == "decimal"
    # This form exposes the same Yes/No group as one XFA choice and two native
    # radio options. Exercise the native options together and leave the alias
    # candidate out of the write request to avoid conflicting writes.
    writable_bindings = {
        "candidate", "native_candidate", "native_radio_option_candidate",
        "choice_list_candidate",
    }
    writable = [field for field in all_result["fields"]
                if field["value_status"] == "blank"
                and field["binding_status_candidate"] in writable_bindings]
    assert len(writable) == (151 if language == "en" else 150)
    assert sum(field["binding_status_candidate"] == "choice_candidate"
               for field in all_result["fields"]) == 1
    values = {}
    for index, field in enumerate(writable, start=1):
        field_id = field["candidate_id"]
        value_type = field["value_type_candidate"]
        binding = field["binding_status_candidate"]
        if binding == "native_radio_option_candidate":
            label = field["description_candidate"].casefold()
            values[field_id] = "true" if re.search(r"\b(?:yes|oui)\b", label) else "false"
        elif binding == "choice_list_candidate":
            options = field["state_options"]
            values[field_id] = next(option["value"] for option in options
                                    if option.get("label"))
        elif value_type == "text":
            values[field_id] = f"A{index % 10}"
        elif value_type == "identifier":
            values[field_id] = "000123456RC0001"
        elif value_type == "date":
            values[field_id] = "2026-12-31"
        elif value_type == "decimal":
            values[field_id] = "1234.56"
        elif value_type == "integer":
            values[field_id] = "365"
        else:
            pytest.fail(f"unhandled writable value type: {value_type}")
    # A populated zero must stay distinct from the blank baseline read above.
    values[calculated_amount_ids[0]] = "0.00"
    request = tmp_path / f"t2sch572-{language}-fill.json"
    request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest, "values": values,
    }), encoding="utf-8")
    output = tmp_path / f"t2sch572-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert fill_result["status"] == "complete"
    assert len(fill_result["written"]) == (151 if language == "en" else 150)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    assert all(field["evidence"][0]["bbox"] for field in fill_result["written"])
    with pymupdf.open(pdfs[language]) as original, pymupdf.open(output) as rendered:
        for field in [*native_fallback_fields, *day_count_fields, zero_amount_field]:
            evidence = field["evidence"][0]
            clip = pymupdf.Rect(*evidence["bbox"])
            matrix = pymupdf.Matrix(3, 3)
            before = original[evidence["page_index"]].get_pixmap(
                matrix=matrix, clip=clip, alpha=False,
            ).samples
            after = rendered[evidence["page_index"]].get_pixmap(
                matrix=matrix, clip=clip, alpha=False,
            ).samples
            assert before != after, f"filled value is not visibly rendered: {field['candidate_id']}"

    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest,
         *(argument for field_id in values for argument in ("--field", field_id))],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    zero_result = next(field for field in read_result["fields"]
                       if field["candidate_id"] == calculated_amount_ids[0])
    assert zero_result["value_status"] == "present"
    assert zero_result["value"] == "0.00"
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule384_four_page_work_experience_tables_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """Seven hiring-incentive tables and final total roundtrip over four pages."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH384",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    purpose_candidate = by_language[language]["landing_page_purpose_candidate"]
    assert purpose_candidate == manifest["purpose"]
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH384"
    assert description["identity"]["source_language"] == language
    assert description["identity"]["source_title"] == manifest["title"].split(" ", 1)[1]
    assert description["landing_evidence"][0]["purpose_candidate"] == purpose_candidate

    selected = {
        2: "text", 3: "identifier", 4: "date",
        7: "text", 8: "decimal", 10: "decimal", 23: "text", 24: "decimal",
        26: "decimal", 28: "decimal", 33: "text", 34: "decimal", 36: "decimal",
        49: "text", 50: "decimal", 52: "decimal", 54: "decimal",
        83: "text", 84: "decimal", 86: "decimal", 105: "decimal",
        151: "text", 152: "decimal", 154: "decimal", 157: "decimal",
        176: "text", 177: "decimal", 179: "decimal", 182: "decimal", 190: "decimal",
    }
    expected_labels = {
        2: ("Corporation's name.", "Nom de la société."),
        3: (
            "Business Number. 9 numbers, 2 letters, and 4 numbers.",
            "Numéro d'entreprise. 9 chiffres, 2 lettres, et 4 chiffres.",
        ),
        7: (
            "Column A1. Line 150. Name of qualifying youth. Row 1.",
            "Colonne A1. Ligne 150. Nom de l'élève admissible. Rangée 1.",
        ),
        10: (
            "Column D1. Line 170. Lesser of C1 and maximum amount. Row 1.",
            "Colonne D1. Ligne 170. Le moins élevé de C1 ou du montant maximum. Rangée 1.",
        ),
        23: (
            "Column A1. Line 150. Name of qualifying youth. Row 5.",
            "Colonne A1. Ligne 150. Nom de l'élève admissible. Rangée 5.",
        ),
        33: (
            "Column A2. Line 250. Name of co-op student. Maximum 5 placements per co-op student. Row 1.",
            "Colonne A2. Ligne 250. Nom de l'élève inscrit à un programme d'enseignement coopératif. Maximum de 5 stages par élève inscrit. Rangée 1.",
        ),
        52: (
            "Column D2. Line 270. Lesser of C2 and maximum amount. Row 5.",
            "Colonne D2. Ligne 270. Le moins élevé de C2 ou du montant maximum. Rangée 5.",
        ),
        83: (
            "Column A4. Line 450. Name of qualifying apprentice. Row 1.",
            "Colonne A4. Ligne 450. Nom de l'apprenti admissible. Rangée 1.",
        ),
        151: (
            "Column A6. Line 750. Name of qualifying apprentice. Row 5.",
            "Colonne A6. Ligne 750. Nom de l'apprenti admissible. Rangée 5.",
        ),
        176: (
            "Column A7. Line 650. Name of qualifying journeyperson. Qualifying periods of employment totalling up to 24 months. Row 5.",
            "Colonne A7. Ligne 650. Nom du compagnon admissible. Périodes d'emploi admissibles totalisant 24 mois maximum. Rangée 5.",
        ),
        190: (
            "Amount H. Manitoba paid work experience tax credit. Total of amounts A to G. Enter amount H on line 622 of Schedule 5.",
            "Montant H. Crédit d'impôt du Manitoba pour l'expérience de travail rémunéré. Total des montants A à G. Inscrivez le montant H à la ligne 622 de l'annexe 5.",
        ),
    }
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for number, expected_type in selected.items():
        field_id = f"xfa:{number:05d}"
        candidate = candidates[field_id]
        assert candidate["value_type_candidate"] == expected_type
        assert candidate["review_status"] == "review_required"
        assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"
        widget = candidate["widget_candidates"][0]
        assert widget["page_index"] == (0 if number <= 28 else 1 if number <= 78 else 2 if number <= 130 else 3)
        assert widget["display_bbox"]
        if expected_type == "decimal":
            assert candidate["dataset_status"] == "explicit_no_bind"
    for number, labels in expected_labels.items():
        assert candidates[f"xfa:{number:05d}"]["localization"]["description_candidate"] == labels[
            0 if language == "en" else 1
        ]

    request_path = ROOT / f"specs/examples/t2sch384-generic-fill.{language}.json"
    request = json.loads(request_path.read_text(encoding="utf-8"))
    values = request["values"]
    assert set(values) == {f"xfa:{number:05d}" for number in selected}
    assert request["template_sha256"] == digest
    field_args = [arg for field_id in values for arg in ("--field", field_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"t2sch384-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request_path), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule383_manitoba_tax_calculation_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """One-page Manitoba income apportionment and tax lines roundtrip."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH383",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    purpose_candidate = by_language[language]["landing_page_purpose_candidate"]
    assert purpose_candidate == manifest["purpose"]
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH383"
    assert description["identity"]["source_language"] == language
    assert description["identity"]["source_title"] == manifest["title"].split(" ", 1)[1]
    assert description["landing_evidence"][0]["purpose_candidate"] == purpose_candidate
    selected = {
        "xfa:00001": "text", "xfa:00002": "identifier", "xfa:00003": "date",
        **{f"xfa:{number:05d}": "decimal" for number in
           (5, 6, 7, 8, 9, 10, 12, 14, 15, 16, 17, 18, 19, 21)},
    }
    expected_labels = {
        "xfa:00001": ("Corporation's name.", "Nom de la société."),
        "xfa:00002": (
            "Business number. 9 digits, 2 letters, and 4 digits.",
            "Numéro d'entreprise. 9 chiffres, 2 lettres, et 4 chiffres.",
        ),
        "xfa:00015": (
            "Amount 1F. Income eligible for Manitoba lower tax rate. Amount 1E multiplied by the result of taxable income for Manitoba divided by taxable income for all provinces.",
            "Montant 1F. Revenu admissible au taux d'imposition inférieur du Manitoba. Montant 1E multiplié par le résultat de revenu imposable pour le Manitoba divisé par revenu imposable pour toutes les provinces.",
        ),
        "xfa:00018": (
            "Amount 2A. Manitoba tax at the higher rate. Amount 1G multiplied by 12%.",
            "Montant 2A. Impôt au taux supérieur du Manitoba. Montant 1G multiplié par 12 %.",
        ),
        "xfa:00021": (
            "Amount 2C. Manitoba tax before credits. Amount 2A minus amount 2B.",
            "Montant 2C. Impôt du Manitoba avant les crédits. Montant 2A moins montant 2B.",
        ),
    }
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, expected_type in selected.items():
        candidate = candidates[field_id]
        assert candidate["value_type_candidate"] == expected_type
        assert candidate["review_status"] == "review_required"
        assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"
        widget = candidate["widget_candidates"][0]
        assert widget["page_index"] == 0
        assert widget["display_bbox"]
    for field_id, labels in expected_labels.items():
        assert candidates[field_id]["localization"]["description_candidate"] == labels[
            0 if language == "en" else 1
        ]

    request_path = ROOT / f"specs/examples/t2sch383-generic-fill.{language}.json"
    request = json.loads(request_path.read_text(encoding="utf-8"))
    values = request["values"]
    assert set(values) == set(selected)
    assert request["template_sha256"] == digest
    field_args = [arg for field_id in values for arg in ("--field", field_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"t2sch383-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request_path), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule6_disposition_table_and_capital_gain_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """Disposition rows, dates, amounts, and explicit no-bind totals roundtrip."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH6",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    purpose_candidate = by_language[language]["landing_page_purpose_candidate"]
    assert purpose_candidate == manifest["purpose"]
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH6"
    assert description["identity"]["source_language"] == language
    assert description["landing_evidence"][0]["purpose_candidate"] == purpose_candidate
    expected_rule = (
        "Use this schedule if your corporation disposed of (actual or deemed) capital property"
        if language == "en" else
        "Utilisez cette annexe si votre société a, dans l'année d'imposition, effectué une disposition"
    )
    rule = next(item for item in description["pdf_rule_candidates"]
                if expected_rule in item["text"])
    assert rule["language"] == language
    assert rule["kind_candidate"] == "eligibility_condition"
    assert rule["review_status"] == "review_required"
    assert rule["logic_status"] == "text_only"
    assert rule["page_index"] == 0
    assert rule["bbox"]
    assert len(rule["source_spans"]) >= 2
    assert all(span["page_index"] == 0 and span["bbox"] for span in rule["source_spans"])
    expected_transfer = (
        "Enter amount R on line 113 of Schedule 1." if language == "en"
        else "Inscrivez le montant R à la ligne 113 de l'annexe 1."
    )
    transfer_rule = next(item for item in description["pdf_rule_candidates"]
                         if item["text"] == expected_transfer)
    transfer_reference = transfer_rule["printed_reference_candidates"][0]
    assert transfer_reference["identifiers"] == ["113"]
    assert transfer_reference["kind_candidate"] == "line"
    assert transfer_reference["role_candidate"] == "destination"
    assert transfer_reference["review_status"] == "review_required"
    assert transfer_reference["resolution_status"] == "unresolved"
    assert transfer_reference["same_document_field_match_candidates"][0][
        "field_candidate_id"
    ] == "xfa:00311"
    assert transfer_reference["same_document_field_match_candidates"][0][
        "target_status"
    ] == "unresolved"

    selected = {
        "xfa:00001": ("text", 0), "xfa:00002": ("identifier", 0),
        "xfa:00003": ("date", 0), "xfa:00007": ("integer", 0),
        "xfa:00008": ("text", 0), "xfa:00009": ("text", 0),
        "xfa:00010": ("date", 0), "xfa:00011": ("decimal", 0),
        "xfa:00012": ("decimal", 0), "xfa:00013": ("decimal", 0),
        "xfa:00014": ("decimal", 0), "xfa:00309": ("decimal", 3),
        "xfa:00310": ("decimal", 3), "xfa:00311": ("decimal", 3),
    }
    expected_labels = {
        "xfa:00007": (
            "Line 100. Column 1. Number of shares. Row 1.",
            "Ligne 100. Colonne 1. Nombre d'actions. Rangée 1.",
        ),
        "xfa:00010": (
            "Line 110. Column 4. Date of acquisition. Year 4 digits. Month 2 digits. Day 2 digits. Row 1.",
            "Ligne 110. Colonne 4. Date d'acquisition. Année 4 chiffres. Mois 2 chiffres. Jour 2 chiffres. Rangée 1.",
        ),
        "xfa:00014": (
            "Line 150. Column 8. Gain or loss. Column 5 minus columns 6 and 7. Row 1.",
            "Ligne 150. Colonne 8. Gain ou perte. Colonne 5 moins colonnes 6 et 7. Rangée 1.",
        ),
        "xfa:00310": (
            "Amount Q. Total capital losses. If amount P is negative, enter amount P. If amount P is positive, enter zero. Enter amount Q on line 210 of Schedule 4.",
            "Montant Q. Total des pertes en capital. Si le montant P est négatif, inscrivez le montant P. Si le montant P est positif, inscrivez zéro. Inscrivez le montant Q à la ligne 210 de l'annexe 4.",
        ),
        "xfa:00311": (
            "Amount R. Taxable capital gains. If amount P is positive, enter the result of amount P multiplied by 50%; if amount P is negative, enter zero. Enter amount R on line 113 of Schedule 1.",
            "Montant R. Gains en capital imposables. Si le montant P est positif, inscrivez le résultat du montant P multiplié par 50 %. Si le montant P est négatif, inscrivez zéro. Inscrivez le montant R à la ligne 113 de l'annexe 1.",
        ),
    }
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    assert candidates["xfa:00003"]["format_picture"] == "text{99999999}"
    assert candidates["xfa:00010"]["format_picture"] == "text{9999-99-99}"
    for field_id, (expected_type, page_index) in selected.items():
        candidate = candidates[field_id]
        assert candidate["value_type_candidate"] == expected_type
        assert candidate["review_status"] == "review_required"
        assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"
        widget = candidate["widget_candidates"][0]
        assert widget["page_index"] == page_index
        assert widget["display_bbox"]
    for field_id, labels in expected_labels.items():
        assert candidates[field_id]["localization"]["description_candidate"] == labels[
            0 if language == "en" else 1
        ]
    assert all(candidates[field_id]["dataset_status"] == "explicit_no_bind"
               for field_id in ("xfa:00309", "xfa:00310", "xfa:00311"))

    request_path = ROOT / f"specs/examples/t2sch6-generic-fill.{language}.json"
    request = json.loads(request_path.read_text(encoding="utf-8"))
    values = request["values"]
    assert set(values) == set(selected)
    assert request["template_sha256"] == digest
    field_args = [arg for field_id in values for arg in ("--field", field_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"t2sch6-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request_path), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute(
            "SELECT count(*) FROM intake_pdf_rule_candidates WHERE sha256=? AND candidate_id=?",
            (digest, rule["candidate_id"]),
        ).fetchone()[0] == 1


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule13_reserve_table_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """Identity, reserve-table rows, and totals roundtrip without its manifest mappings."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH13",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    purpose_candidate = by_language[language]["landing_page_purpose_candidate"]
    assert purpose_candidate == manifest["purpose"]
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH13"
    assert description["identity"]["source_language"] == language
    assert description["landing_evidence"][0]["purpose_candidate"] == purpose_candidate

    selected = {
        "xfa:00001": "text", "xfa:00002": "identifier", "xfa:00003": "date",
        "xfa:00004": "text", "xfa:00005": "decimal", "xfa:00007": "decimal",
        "xfa:00024": "text", "xfa:00025": "decimal", "xfa:00027": "decimal",
        "xfa:00028": "decimal", "xfa:00030": "decimal",
        "xfa:00031": "decimal", "xfa:00033": "decimal",
    }
    expected_labels = {
        "xfa:00001": ("Name of corporation.", "Nom de la société."),
        "xfa:00004": (
            "Line 001. Description of property. Row 1.",
            "Ligne 001. Description du bien. Rangée 1.",
        ),
        "xfa:00024": (
            "Line 001. Description of property. Row 6.",
            "Ligne 001. Description du bien. Rangée 6.",
        ),
        "xfa:00030": (
            "Line 010. Balance at the end of the year. Total.",
            "Ligne 010. Solde à la fin de l'année. Total.",
        ),
        "xfa:00031": (
            "Line 110. Balance at the beginning of the year. Reserve for doubtful debts.",
            "Ligne 110. Solde au début de l'année. Provision pour créances douteuses.",
        ),
    }
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, expected_type in selected.items():
        candidate = candidates[field_id]
        assert candidate["value_type_candidate"] == expected_type
        assert candidate["review_status"] == "review_required"
        assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"
        assert candidate["widget_candidates"][0]["page_index"] == 0
        assert candidate["widget_candidates"][0]["display_bbox"]
    for field_id, labels in expected_labels.items():
        assert candidates[field_id]["localization"]["description_candidate"] == labels[
            0 if language == "en" else 1
        ]

    request_path = ROOT / f"specs/examples/t2sch13-generic-fill.{language}.json"
    request = json.loads(request_path.read_text(encoding="utf-8"))
    values = request["values"]
    assert set(values) == set(selected)
    assert request["template_sha256"] == digest
    field_args = [arg for field_id in values for arg in ("--field", field_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"t2sch13-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request_path), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule15_deferred_income_plan_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """Corporation identity, repeated plan rows, and reconciliation amounts roundtrip."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH15",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    assert by_language[language]["landing_page_purpose_candidate"] == manifest["purpose"]
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH15"
    assert description["identity"]["source_language"] == language
    assert description["landing_evidence"][0]["purpose_candidate"] == manifest["purpose"]

    selected = {
        "xfa:00002": "text", "xfa:00003": "identifier",
        "xfa:00008": "decimal", "xfa:00009": "text", "xfa:00010": "text",
        "xfa:00011": "text", "xfa:00068": "decimal", "xfa:00069": "text",
        "xfa:00070": "text", "xfa:00071": "text", "xfa:00073": "decimal",
        "xfa:00074": "decimal", "xfa:00075": "decimal",
    }
    expected_labels = {
        "xfa:00002": ("Name of corporation", "Raison sociale"),
        "xfa:00003": (
            "Business number. 9 digits, 2 letters, and 4 digits.",
            "Numéro d'entreprise. 9 chiffres, 2 lettres, et 4 chiffres.",
        ),
        "xfa:00008": (
            "Row 1. Column 200. Amount of contribution $. See note 2.",
            "Rangée 1. Colonne 200. Montant de la contribution $. Lisez la remarque 2.",
        ),
        "xfa:00068": (
            "Row 11. Column 200. Amount of contribution $. See note 2.",
            "Rangée 11. Colonne 200. Montant de la contribution $. Lisez la remarque 2.",
        ),
        "xfa:00073": (
            "Amount A. Total of all amounts indicated in column 200 of this schedule.",
            "Montant A. Total de tous les montants inscrits à la colonne 200 de cette annexe.",
        ),
        "xfa:00074": (
            "Amount B. Total of all amounts for deferred income plans deducted in your financial statements.",
            "Montant B. Le total de tous les montants déduits dans vos états financiers pour les régimes de revenu différé.",
        ),
        "xfa:00075": (
            "Amount C. Deductible amount for contributions to deferred income plans. Amount A minus amount B. If negative, enter 0. Enter amount C on line 417 of Schedule 1.",
            "Montant C. Montant déductible pour contributions à des régimes de revenu différé. Montant A moins montant B. Si négatif, inscrivez 0. Inscrivez le montant C à la ligne 417 de l'annexe 1.",
        ),
    }
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    assert len(candidates) == 76
    for field_id, expected_type in selected.items():
        candidate = candidates[field_id]
        assert candidate["value_type_candidate"] == expected_type
        assert candidate["review_status"] == "review_required"
        assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"
        assert len(candidate["widget_candidates"]) == 1
        assert candidate["widget_candidates"][0]["page_index"] == 0
        assert candidate["widget_candidates"][0]["display_bbox"]
    for field_id, labels in expected_labels.items():
        assert candidates[field_id]["localization"]["description_candidate"] == labels[
            0 if language == "en" else 1
        ]
    assert candidates["xfa:00075"]["printed_identifier"] == "417"
    assert candidates["xfa:00075"]["identifier_kind"] == "line"

    request_path = ROOT / f"specs/examples/t2sch15-generic-fill.{language}.json"
    request = json.loads(request_path.read_text(encoding="utf-8"))
    values = request["values"]
    assert set(values) == set(selected)
    assert request["template_sha256"] == digest
    field_args = [arg for field_id in values for arg in ("--field", field_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"t2sch15-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request_path), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule17_credit_union_deductions_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """Repeated credit-union rows and three-page tax inputs roundtrip generically."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH17",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    assert by_language[language]["landing_page_purpose_candidate"] == manifest["purpose"]
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH17"
    assert description["identity"]["source_language"] == language
    assert description["landing_evidence"][0]["purpose_candidate"] == manifest["purpose"]

    selected = {
        "xfa:00001": "text", "xfa:00002": "identifier",
        "xfa:00004": "decimal", "xfa:00005": "decimal", "xfa:00006": "decimal",
        "xfa:00016": "decimal", "xfa:00017": "decimal", "xfa:00018": "decimal",
        "xfa:00019": "decimal", "xfa:00020": "decimal", "xfa:00021": "decimal",
        "xfa:00039": "decimal", "xfa:00044": "decimal", "xfa:00048": "decimal",
        "xfa:00060": "decimal", "xfa:00063": "decimal", "xfa:00065": "decimal",
        "xfa:00082": "decimal", "xfa:00088": "decimal",
    }
    expected_labels = {
        "xfa:00004": (
            "Line 100. Interest payable by all members of class. Row 1.",
            "Ligne 100. Intérêts payables par tous les membres de la catégorie. Rangée 1.",
        ),
        "xfa:00016": (
            "Line 100. Interest payable by all members of class. Row 5.",
            "Ligne 100. Intérêts payables par tous les membres de la catégorie. Rangée 5.",
        ),
        "xfa:00019": (
            "Line 305. Total allocations in proportion to borrowing.",
            "Ligne 305. Total des répartitions proportionnelles à l'importance de l'emprunt.",
        ),
        "xfa:00063": (
            "Line 502. Taxable income for Manitoba for the tax year. Amount 1A from Schedule 383, Manitoba Corporation Tax Calculation.",
            "Ligne 502. Revenu imposable pour le Manitoba pour l'année d'imposition. Montant 1A de l'annexe 383, Calcul de l'impôt du Manitoba pour les sociétés.",
        ),
        "xfa:00065": (
            "Amount 3A. Preferred-rate amount at the end of the previous tax year, including any transfers. Amount 3K.",
            "Montant 3A. Montant imposable à taux réduit à la fin de l'année d'imposition précédente, y compris les transferts. Montant 3K.",
        ),
        "xfa:00082": (
            "Line 652. Amount 3H multiplied by 12%. Enter amount from line 652 at amount 2B of Schedule 383, Manitoba Corporation Tax Calculation.",
            "Ligne 652. Montant 3H multiplié par 12 %. Inscrivez le montant de la ligne 652 au montant 2B de l'annexe 383, Calcul de l'impôt du Manitoba pour les sociétés.",
        ),
        "xfa:00088": (
            "Line 802. Preferred-rate amount at the end of the tax year. Total of amounts 3I, 3J and 3K. Instance 1.",
            "Ligne 802. Montant imposable à taux réduit à la fin de l'année d'imposition. Total des montants 3I, 3J et 3K. Cas 1.",
        ),
    }
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    assert len(candidates) == (93 if language == "en" else 92)
    assert description["pdf"]["page_count"] == 3
    assert all(field["review_status"] == "review_required" for field in candidates.values())
    pages = set()
    for field_id, expected_type in selected.items():
        candidate = candidates[field_id]
        assert candidate["value_type_candidate"] == expected_type
        assert candidate["review_status"] == "review_required"
        assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"
        assert len(candidate["widget_candidates"]) == 1
        widget = candidate["widget_candidates"][0]
        assert widget["display_bbox"]
        pages.add(widget["page_index"])
    assert pages == {0, 1, 2}
    for field_id, labels in expected_labels.items():
        assert candidates[field_id]["localization"]["description_candidate"] == labels[
            0 if language == "en" else 1
        ]

    request_path = ROOT / f"specs/examples/t2sch17-generic-fill.{language}.json"
    request = json.loads(request_path.read_text(encoding="utf-8"))
    values = request["values"]
    assert set(values) == set(selected)
    assert request["template_sha256"] == digest
    field_args = [arg for field_id in values for arg in ("--field", field_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"t2sch17-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request_path), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule385_odour_credit_carryforward_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """Credit expiry rollforward and 10-year carryforward rows roundtrip."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH385",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    purpose_candidate = by_language[language]["landing_page_purpose_candidate"]
    assert purpose_candidate == manifest["purpose"]
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH385"
    assert description["identity"]["source_language"] == language
    assert description["identity"]["source_title"] == manifest["title"].split(" ", 1)[1]
    assert description["landing_evidence"][0]["purpose_candidate"] == purpose_candidate

    selected = {
        "xfa:00001": "text", "xfa:00002": "identifier", "xfa:00003": "date",
        "xfa:00004": "decimal", "xfa:00005": "decimal", "xfa:00006": "decimal",
        "xfa:00007": "decimal", "xfa:00008": "decimal", "xfa:00009": "decimal",
        "xfa:00011": "decimal", "xfa:00012": "decimal", "xfa:00013": "date",
        "xfa:00014": "decimal", "xfa:00033": "date", "xfa:00034": "decimal",
        "xfa:00035": "decimal",
    }
    expected_labels = {
        "xfa:00001": ("Corporation's name.", "Nom de la société."),
        "xfa:00004": (
            "Amount A. Credit at the end of the preceding taxation year.",
            "Montant A. Crédit disponible à la fin de l'année d'imposition précédente.",
        ),
        "xfa:00006": (
            "Line 105. Credit at the beginning of the tax year, amount A minus line 104. Instance 1.",
            "Ligne 105. Crédit disponible au début de l'année d'imposition, montant A moins ligne 104. Cas 1.",
        ),
        "xfa:00012": (
            "Line 200. Closing balance - credit available for carryforward, amount B minus line 160.",
            "Ligne 200. Solde de fermeture – crédit disponible pouvant être reporté à une année suivante, montant B moins ligne 160.",
        ),
        "xfa:00013": (
            "Year of origin. 10th previous tax year ending on. Year 4 digits. Month 2 digits. Day 2 digits.",
            "Année d'origine. Dixième année d'imposition précédente se terminant le. Année 4 chiffres. Mois 2 chiffres. Jour 2 chiffres.",
        ),
        "xfa:00014": (
            "Credit available for carryforward . 10th previous tax year ending on.",
            "Crédit disponible pour report aux années suivantes. 10e année d'imposition précédente se terminant le.",
        ),
        "xfa:00033": (
            "Year of origin. Current tax year ending on. Year 4 digits. Month 2 digits. Day 2 digits.",
            "Année d'origine. Année d'imposition courante se terminant le. Année 4 chiffres. Mois 2 chiffres. Jour 2 chiffres.",
        ),
        "xfa:00035": (
            "Credit available for carryforward. Total, equals line 200.",
            "Crédit disponible pour report aux années suivantes. Total, est égal à la ligne 200.",
        ),
    }
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    for field_id, expected_type in selected.items():
        candidate = candidates[field_id]
        assert candidate["value_type_candidate"] == expected_type
        assert candidate["review_status"] == "review_required"
        assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"
        assert candidate["widget_candidates"][0]["page_index"] == 0
        assert candidate["widget_candidates"][0]["display_bbox"]
        if expected_type == "decimal":
            assert candidate["dataset_status"] == "explicit_no_bind"
    for field_id, labels in expected_labels.items():
        assert candidates[field_id]["localization"]["description_candidate"] == labels[
            0 if language == "en" else 1
        ]
    assert candidates["xfa:00006"]["localization"]["description_method"] == (
        "xfa-assist-speak-v1" if language == "en"
        else "localized_line_prefix_over_xfa_label_v1"
    )

    request_path = ROOT / f"specs/examples/t2sch385-generic-fill.{language}.json"
    request = json.loads(request_path.read_text(encoding="utf-8"))
    values = request["values"]
    assert set(values) == set(selected)
    assert request["template_sha256"] == digest
    field_args = [arg for field_id in values for arg in ("--field", field_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"t2sch385-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request_path), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_manifest_free_t2_schedule75_recovers_purpose_from_xfa_template(
    tmp_path, monkeypatch, capsys,
):
    """The English dynamic XFA edition exposes purpose in template XML, not page text."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, _, by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH75",
    )
    for language in ("en", "fr"):
        manifest = manifests[language]
        assert manifest["purpose"] == ""
        discovery = by_language[language]
        purpose = discovery["landing_page_purpose_candidate"]
        assert purpose
        assert purpose.startswith(
            "Use this schedule to calculate your clean technology investment tax credit"
            if language == "en" else
            "Utilisez cette annexe pour calculer votre crédit d'impôt à l'investissement"
        )
        expected_method = (
            "pdf-xfa-template-purpose-instruction-v1" if language == "en"
            else "pdf-first-page-purpose-bullet-v1"
        )
        assert discovery["landing_page_purpose_method"] == expected_method
        description = describe_intake(database, sha256=manifest["sha256"])["documents"][0]
        assert description["identity"]["source_form_id"] == "T2SCH75"
        assert description["identity"]["source_language"] == language
        assert description["landing_evidence"][0]["purpose_candidate"] == purpose
        assert description["landing_evidence"][0]["purpose_method"] == expected_method
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule353_related_corporation_table_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """Repeated related-corporation rows and no-bind allocations roundtrip."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH353",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    purpose_candidate = by_language[language]["landing_page_purpose_candidate"]
    assert purpose_candidate
    assert purpose_candidate.startswith(
        "Use this schedule if you are related financial institutions"
        if language == "en" else
        "Utilisez cette annexe si vous êtes des institutions financières liées"
    )
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH353"
    assert description["identity"]["source_language"] == language
    assert description["identity"]["source_title"] == manifest["title"].split(" ", 1)[1]
    purpose = description["landing_evidence"][0]
    assert purpose["purpose_candidate"] == purpose_candidate
    assert purpose["purpose_method"] == "pdf-first-page-purpose-bullet-v1"
    assert purpose["evidence_method"] == "pdf-first-page-purpose-bullet-v1"
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    expected = (
        {
            "xfa:00001": ("Line 200. Name of each corporation that is a member of the related group. Row 1.", "text"),
            "xfa:00002": ("Line 300. Business Number. If a corporation is not registered, enter NR. Row 1.", "identifier"),
            "xfa:00003": ("Line 400. Allocation of basic capital deduction for the year. Row 1.", "decimal"),
            "xfa:00034": ("Line 200. Name of each corporation that is a member of the related group. Row 12.", "text"),
            "xfa:00035": ("Line 300. Business Number. If a corporation is not registered, enter NR. Row 12.", "identifier"),
            "xfa:00036": ("Line 400. Allocation of basic capital deduction for the year. Row 12.", "decimal"),
            "xfa:00037": ("Line 410. Total.", "decimal"),
        }
        if language == "en" else
        {
            "xfa:00001": ("Ligne 200. Nom de chaque société membre du groupe lié. Rangée 1.", "text"),
            "xfa:00002": ("Ligne 300. Numéro d'entreprise. Si la société n'est pas enregistrée, inscrivez PE. Rangée 1.", "identifier"),
            "xfa:00003": ("Ligne 400. Répartition de l'abattement de capital de base pour l'année. Rangée 1.", "decimal"),
            "xfa:00034": ("Ligne 200. Nom de chaque société membre du groupe lié. Rangée 12.", "text"),
            "xfa:00035": ("Ligne 300. Numéro d'entreprise. Si la société n'est pas enregistrée, inscrivez PE. Rangée 12.", "identifier"),
            "xfa:00036": ("Ligne 400. Répartition de l'abattement de capital de base pour l'année. Rangée 12.", "decimal"),
            "xfa:00037": ("Ligne 410. Total.", "decimal"),
        }
    )
    for candidate_id, (label, value_type) in expected.items():
        candidate = candidates[candidate_id]
        assert candidate["localization"]["description_candidate"] == label
        assert candidate["value_type_candidate"] == value_type
        assert candidate["review_status"] == "review_required"
        assert candidate["widget_candidates"][0]["display_bbox"]
        if value_type == "decimal":
            assert candidate["dataset_status"] == "explicit_no_bind"
            assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"

    request_path = ROOT / f"specs/examples/t2sch353-generic-fill.{language}.json"
    request = json.loads(request_path.read_text(encoding="utf-8"))
    values = request["values"]
    field_ids = list(expected)
    assert set(values) == set(field_ids)
    assert request["template_sha256"] == digest
    field_args = [arg for candidate_id in field_ids for arg in ("--field", candidate_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"t2sch353-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request_path), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule306_related_group_allocation_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """Header, native format, and input type evidence compose across 12 rows."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, _ = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH306",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH306"
    assert description["identity"]["source_language"] == language
    assert description["landing_evidence"][0]["purpose_candidate"] == manifest["purpose"]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    expected_headers = (
        {"xfa:00002": "Name of each corporation that is a member of the related group (row 1)",
         "xfa:00003": 'Business Number (if a corporation is not registered, enter "NR") (row 1)',
         "xfa:00004": "Allocation of capital deduction for the year $ (row 1)",
         "xfa:00035": "Name of each corporation that is a member of the related group (row 12)",
         "xfa:00036": 'Business Number (if a corporation is not registered, enter "NR") (row 12)',
         "xfa:00037": "Allocation of capital deduction for the year $ (row 12)"}
        if language == "en" else
        {"xfa:00002": "Raison sociale de toutes les sociétés membres du groupe lié (rangée 1)",
         "xfa:00003": "Numéro d'entreprise (si la société n'est pas enregistrée, inscrivez « PE ») (rangée 1)",
         "xfa:00004": "Répartition de l'abattement de capital pour l'année $ (rangée 1)",
         "xfa:00035": "Raison sociale de toutes les sociétés membres du groupe lié (rangée 12)",
         "xfa:00036": "Numéro d'entreprise (si la société n'est pas enregistrée, inscrivez « PE ») (rangée 12)",
         "xfa:00037": "Répartition de l'abattement de capital pour l'année $ (rangée 12)"}
    )
    for candidate_id, header in expected_headers.items():
        candidate = candidates[candidate_id]
        assert candidate["localization"]["description_candidate"] == header
        assert candidate["localization"]["description_method"] == "xfa_table_column_header_v1"
        assert candidate["review_status"] == "review_required"
        assert candidate["widget_candidates"][0]["display_bbox"]
    for candidate_id in ("xfa:00003", "xfa:00036"):
        assert candidates[candidate_id]["value_type_candidate"] == "identifier"
        assert candidates[candidate_id]["value_type_method"] == "xfa_business_number_format_and_label_v1"
    for candidate_id in ("xfa:00004", "xfa:00037"):
        assert candidates[candidate_id]["value_type_candidate"] == "decimal"

    request = ROOT / f"specs/examples/t2sch306-generic-fill.{language}.json"
    values = json.loads(request.read_text(encoding="utf-8"))["values"]
    assert set(values) == {
        "xfa:00002", "xfa:00003", "xfa:00004", "xfa:00035", "xfa:00036", "xfa:00037",
    }
    assert json.loads(request.read_text(encoding="utf-8"))["template_sha256"] == digest
    field_args = [arg for candidate_id in values for arg in ("--field", candidate_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"t2sch306-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule303_french_xfa_table_path_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """English Row/Cell and French Rangée/Cellule paths share one table reader."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, _ = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH303",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH303"
    assert description["identity"]["source_language"] == language
    assert description["landing_evidence"][0]["purpose_candidate"] == manifest["purpose"]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    last_receipt_id, last_amount_id, last_row_number = (
        ("xfa:00013", "xfa:00014", 6) if language == "en" else
        ("xfa:00011", "xfa:00012", 4)
    )
    expected_headers = (
        {"xfa:00005": "Tax credit receipt number (row 2)",
         "xfa:00006": "Newfoundland and Labrador direct equity tax credit (row 2)",
         last_receipt_id: f"Tax credit receipt number (row {last_row_number})",
         last_amount_id: f"Newfoundland and Labrador direct equity tax credit (row {last_row_number})"}
        if language == "en" else
        {"xfa:00005": "Numéro du reçu du crédit d'impôt (rangée 1)",
         "xfa:00006": "Crédit d''impôt de Terre-Neuve-et- Labrador pour placements directs en capital de risque (rangée 1)",
         last_receipt_id: f"Numéro du reçu du crédit d'impôt (rangée {last_row_number})",
         last_amount_id: f"Crédit d''impôt de Terre-Neuve-et- Labrador pour placements directs en capital de risque (rangée {last_row_number})"}
    )
    for candidate_id, header in expected_headers.items():
        candidate = candidates[candidate_id]
        assert candidate["localization"]["description_candidate"] == header
        assert candidate["localization"]["description_method"] == "xfa_table_column_header_v1"
        assert candidate["review_status"] == "review_required"
        assert candidate["widget_candidates"][0]["display_bbox"]
    for candidate_id in ("xfa:00005", last_receipt_id):
        assert candidates[candidate_id]["value_type_candidate"] == "identifier"
        assert candidates[candidate_id]["value_type_method"] == "xfa_receipt_number_label_v1"
    for candidate_id in ("xfa:00006", last_amount_id):
        assert candidates[candidate_id]["value_type_candidate"] == "decimal"

    request = ROOT / f"specs/examples/t2sch303-generic-fill.{language}.json"
    values = json.loads(request.read_text(encoding="utf-8"))["values"]
    assert set(values) == {
        "xfa:00002", "xfa:00003", "xfa:00005", "xfa:00006", last_receipt_id, last_amount_id,
    }
    assert json.loads(request.read_text(encoding="utf-8"))["template_sha256"] == digest
    field_args = [arg for candidate_id in values for arg in ("--field", candidate_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"t2sch303-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule302_certificate_table_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """Certificate-number labels retain identifier type beside no-bind amounts."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, _ = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH302",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH302"
    assert description["identity"]["source_language"] == language
    assert description["landing_evidence"][0]["purpose_candidate"] == manifest["purpose"]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    expected_headers = (
        {"xfa:00005": "Certficate number (row 1)",
         "xfa:00006": "Amount of the Newfoundland and Labrador film and video industry tax credit (row 1)",
         "xfa:00041": "Certficate number (row 19)",
         "xfa:00042": "Amount of the Newfoundland and Labrador film and video industry tax credit (row 19)"}
        if language == "en" else
        {"xfa:00005": "Numéro du certificat (rangée 1)",
         "xfa:00006": "Montant du crédit d'impôt de Terre-Neuve-et-Labrador pour production cinématographique (rangée 1)",
         "xfa:00041": "Numéro du certificat (rangée 19)",
         "xfa:00042": "Montant du crédit d'impôt de Terre-Neuve-et-Labrador pour production cinématographique (rangée 19)"}
    )
    for candidate_id, header in expected_headers.items():
        candidate = candidates[candidate_id]
        assert candidate["localization"]["description_candidate"] == header
        assert candidate["localization"]["description_method"] == "xfa_table_column_header_v1"
        assert candidate["review_status"] == "review_required"
        assert candidate["widget_candidates"][0]["display_bbox"]
    for candidate_id in ("xfa:00005", "xfa:00041"):
        assert candidates[candidate_id]["value_type_candidate"] == "identifier"
        assert candidates[candidate_id]["value_type_method"] == "xfa_certificate_number_label_v1"
    for candidate_id in ("xfa:00006", "xfa:00042"):
        assert candidates[candidate_id]["value_type_candidate"] == "decimal"

    request = ROOT / f"specs/examples/t2sch302-generic-fill.{language}.json"
    values = json.loads(request.read_text(encoding="utf-8"))["values"]
    assert set(values) == {
        "xfa:00002", "xfa:00005", "xfa:00006", "xfa:00041", "xfa:00042",
        "xfa:00003" if language == "en" else "xfa:00004",
    }
    assert json.loads(request.read_text(encoding="utf-8"))["template_sha256"] == digest
    field_args = [arg for candidate_id in values for arg in ("--field", candidate_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"t2sch302-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule22_three_column_trust_table_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """Generic table header reuse handles 15 trust rows and three text columns."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, _ = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH22",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH22"
    assert description["identity"]["source_language"] == language
    assert description["landing_evidence"][0]["purpose_candidate"] == manifest["purpose"]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    expected_headers = (
        {"xfa:00005": "Name of non-resident discretionary trust (row 1)",
         "xfa:00006": "Mailing address (row 1)",
         "xfa:00007": "Name of trustee (row 1)",
         "xfa:00047": "Name of non-resident discretionary trust (row 15)",
         "xfa:00048": "Mailing address (row 15)",
         "xfa:00049": "Name of trustee (row 15)"}
        if language == "en" else
        {"xfa:00005": "Nom de la fiducie non résidente à pouvoir discrétionnaire (rangée 1)",
         "xfa:00006": "Adresse postale (rangée 1)",
         "xfa:00007": "Nom du fiduciaire (rangée 1)",
         "xfa:00047": "Nom de la fiducie non résidente à pouvoir discrétionnaire (rangée 15)",
         "xfa:00048": "Adresse postale (rangée 15)",
         "xfa:00049": "Nom du fiduciaire (rangée 15)"}
    )
    for candidate_id, header in expected_headers.items():
        candidate = candidates[candidate_id]
        assert candidate["localization"]["description_candidate"] == header
        assert candidate["localization"]["description_method"] == "xfa_table_column_header_v1"
        assert candidate["review_status"] == "review_required"
        assert candidate["widget_candidates"][0]["display_bbox"]

    request = ROOT / f"specs/examples/t2sch22-generic-fill.{language}.json"
    values = json.loads(request.read_text(encoding="utf-8"))["values"]
    assert set(values) == {
        "xfa:00002", "xfa:00003", "xfa:00005", "xfa:00006", "xfa:00007",
        "xfa:00047", "xfa:00048", "xfa:00049",
    }
    assert json.loads(request.read_text(encoding="utf-8"))["template_sha256"] == digest
    field_args = [arg for candidate_id in values for arg in ("--field", candidate_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"t2sch22-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule19_numbered_table_header_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """Numbered XFA table subforms retain bilingual headers and row identity."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, _ = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH19",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH19"
    assert description["identity"]["source_language"] == language
    assert description["landing_evidence"][0]["purpose_candidate"] == manifest["purpose"]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    expected_headers = (
        {"xfa:00005": "Class of shares (row 1)",
         "xfa:00006": "Percentage owned by non-residents (row 1)",
         "xfa:00047": "Class of shares (row 22)",
         "xfa:00048": "Percentage owned by non-residents (row 22)"}
        if language == "en" else
        {"xfa:00005": "Catégorie d'actions (rangée 1)",
         "xfa:00006": "Pourcentage détenu par des non-résidents (rangée 1)",
         "xfa:00047": "Catégorie d'actions (rangée 22)",
         "xfa:00048": "Pourcentage détenu par des non-résidents (rangée 22)"}
    )
    for candidate_id, header in expected_headers.items():
        candidate = candidates[candidate_id]
        assert candidate["localization"]["description_candidate"] == header
        assert candidate["localization"]["description_method"] == "xfa_table_column_header_v1"
        assert candidate["review_status"] == "review_required"
        assert candidate["widget_candidates"][0]["display_bbox"]
    assert candidates["xfa:00006"]["value_type_candidate"] == "percentage"
    assert candidates["xfa:00048"]["value_type_candidate"] == "percentage"

    request = ROOT / f"specs/examples/t2sch19-generic-fill.{language}.json"
    values = json.loads(request.read_text(encoding="utf-8"))["values"]
    assert set(values) == {
        "xfa:00002", "xfa:00003", "xfa:00005", "xfa:00006", "xfa:00047", "xfa:00048",
    }
    assert json.loads(request.read_text(encoding="utf-8"))["template_sha256"] == digest
    field_args = [arg for candidate_id in values for arg in ("--field", candidate_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"t2sch19-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule44_repeated_transfer_table_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """Generic header inference handles the 22-row transferor table and dates."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, _ = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH44",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH44"
    assert description["identity"]["source_language"] == language
    assert description["landing_evidence"][0]["purpose_candidate"] == manifest["purpose"]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    expected_headers = (
        {"xfa:00005": "Transferor corporation's name (row 1)",
         "xfa:00007": "Date of transfer (YYYY/MM/DD) (row 1)",
         "xfa:00068": "Transferor corporation's name (row 22)",
         "xfa:00070": "Date of transfer (YYYY/MM/DD) (row 22)"}
        if language == "en" else
        {"xfa:00005": "Raison sociale de la société cédante (rangée 1)",
         "xfa:00007": "Date du transfert (AAAA/MM/JJ) (rangée 1)",
         "xfa:00068": "Raison sociale de la société cédante (rangée 22)",
         "xfa:00070": "Date du transfert (AAAA/MM/JJ) (rangée 22)"}
    )
    for candidate_id, header in expected_headers.items():
        candidate = candidates[candidate_id]
        assert candidate["localization"]["description_candidate"] == header
        assert candidate["localization"]["description_method"] == "xfa_table_column_header_v1"
        assert candidate["review_status"] == "review_required"
        assert candidate["widget_candidates"][0]["display_bbox"]
    assert candidates["xfa:00007"]["value_type_candidate"] == "date"
    assert candidates["xfa:00070"]["value_type_candidate"] == "date"

    request = ROOT / f"specs/examples/t2sch44-generic-fill.{language}.json"
    values = json.loads(request.read_text(encoding="utf-8"))["values"]
    assert set(values) == {
        "xfa:00002", "xfa:00003", "xfa:00005", "xfa:00006", "xfa:00007",
        "xfa:00068", "xfa:00069", "xfa:00070",
    }
    assert json.loads(request.read_text(encoding="utf-8"))["template_sha256"] == digest
    field_args = [arg for candidate_id in values for arg in ("--field", candidate_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"t2sch44-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule29_payment_codes_and_amounts(
    tmp_path, monkeypatch, capsys, language,
):
    """Payment-code headers type code columns as identifiers across 13 rows."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, _ = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH29",
    )
    manifest = manifests[language]
    digest = manifest["sha256"]
    description = describe_intake(database, sha256=digest)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH29"
    assert description["identity"]["source_language"] == language
    assert description["landing_evidence"][0]["purpose_candidate"] == manifest["purpose"]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    expected_headers = (
        {"xfa:00007": "Name (list each payee separately) (row 1)",
         "xfa:00009": "Payment code (see note 1) (row 1)",
         "xfa:00055": "Name (list each payee separately) (row 13)",
         "xfa:00057": "Payment code (see note 1) (row 13)"}
        if language == "en" else
        {"xfa:00007": "Nom (inscrire chaque bénéficiaire séparément) (rangée 1)",
         "xfa:00009": "Code de paiement (voir la remarque 1) (rangée 1)",
         "xfa:00055": "Nom (inscrire chaque bénéficiaire séparément) (rangée 13)",
         "xfa:00057": "Code de paiement (voir la remarque 1) (rangée 13)"}
    )
    for candidate_id, header in expected_headers.items():
        candidate = candidates[candidate_id]
        assert candidate["localization"]["description_candidate"] == header
        assert candidate["localization"]["description_method"] == "xfa_table_column_header_v1"
        assert candidate["review_status"] == "review_required"
        assert candidate["widget_candidates"][0]["display_bbox"]
    for candidate_id in ("xfa:00009", "xfa:00057"):
        assert candidates[candidate_id]["value_type_candidate"] == "identifier"
        assert candidates[candidate_id]["value_type_method"] == "xfa_code_column_label_v1"
    assert candidates["xfa:00010"]["value_type_candidate"] == "decimal"
    assert candidates["xfa:00058"]["value_type_candidate"] == "decimal"

    request = ROOT / f"specs/examples/t2sch29-generic-fill.{language}.json"
    values = json.loads(request.read_text(encoding="utf-8"))["values"]
    assert set(values) == {
        "xfa:00002", "xfa:00003", "xfa:00007", "xfa:00009", "xfa:00010",
        "xfa:00055", "xfa:00057", "xfa:00058",
    }
    assert json.loads(request.read_text(encoding="utf-8"))["template_sha256"] == digest
    field_args = [arg for candidate_id in values for arg in ("--field", candidate_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    output = tmp_path / f"t2sch29-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdfs[language]),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule444_form_id_fill_readback(
    tmp_path, monkeypatch, language, capsys,
):
    """An indexed T2 schedule auto-selects a PDF and runs through generic read/fill."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    source = json.loads(
        (ROOT / "data/sources/t2-indexed/T2SCH444/source.json").read_text()
    )
    localized = source["languages"][language]
    pdf = ROOT / localized["pdf_path"]
    digest = localized["sha256"]
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == digest
    database = tmp_path / f"t2sch444-{language}.sqlite"
    artifact_dir = tmp_path / "artifacts"

    def cache_fixture(source_path, directory, suffix, expected_digest):
        assert hashlib.sha256(source_path.read_bytes()).hexdigest() == expected_digest
        cached = Path(directory) / f"{expected_digest}{suffix}"
        cached.parent.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(source_path.read_bytes())
        return cached, expected_digest

    def fetch_landing(url, directory, **_kwargs):
        lang = "fr" if "/fr/" in url else "en"
        item = source["languages"][lang]
        return cache_fixture(
            ROOT / item["landing_snapshot_path"], Path(directory), ".html",
            item["landing_sha256"],
        )

    def fetch_source_pdf(url, directory, **_kwargs):
        lang = "fr" if url.endswith("25f.pdf") else "en"
        item = source["languages"][lang]
        assert url == item["pdf_url"]
        return cache_fixture(
            ROOT / item["pdf_path"], Path(directory), ".pdf", item["sha256"],
        )

    monkeypatch.setattr(harvest_module, "fetch_html", fetch_landing)
    monkeypatch.setattr(harvest_module, "fetch_pdf", fetch_source_pdf)
    inventory_path = ROOT / "specs/evidence/discovery-cra-form-index.json"
    monkeypatch.setattr(sys, "argv", [
        "cra-forms", "harvest-cra-index", "--index-inventory", str(inventory_path),
        "--database", str(database), "--artifact-dir", str(artifact_dir),
        "--form-id", "T2SCH444", "--workers", "2", "--include-static-layout",
    ])
    cli.main()
    harvest = json.loads(capsys.readouterr().out)
    assert harvest["status_counts"] == {"intake_complete": 2}
    assert harvest["coverage"]["pending_refresh"] == 0
    row = next(item for item in harvest["results"] if item["language"] == language)
    assert row["pdf_url"] == localized["pdf_url"]
    assert row["pdf_selection_method"] == "automatic_rank_v2"
    assert row["intake"]["sha256"] == digest

    described = subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", digest], cwd=ROOT, capture_output=True, text=True, check=True,
    )
    description = json.loads(described.stdout)["documents"][0]
    assert description["identity"]["source_form_id"] == "T2SCH444"
    assert description["identity"]["source_language"] == language
    assert description["landing_evidence"][0]["purpose_candidate"] == localized["purpose_candidate"]
    assert description["landing_evidence"][0]["purpose_method"] == "pdf-first-page-purpose-bullet-v1"
    values = json.loads(
        (ROOT / f"specs/examples/t2sch444-generic-fill.{language}.json").read_text()
    )["values"]
    candidates = {item["candidate_id"]: item for item in description["field_candidates"]}
    localized_labels = {
        "xfa:00001": "Corporation's name" if language == "en" else "Nom de la société",
        "xfa:00002": "Business number" if language == "en" else "Numéro d'entreprise",
    }
    for candidate_id, label in localized_labels.items():
        candidate = candidates[candidate_id]
        assert label in candidate["localization"]["description_candidate"]
        expected_type = "identifier" if candidate_id == "xfa:00002" else "text"
        assert candidate["value_type_candidate"] == expected_type
        assert candidate["value_type_method"] == (
            "xfa_business_number_format_and_label_v1"
            if candidate_id == "xfa:00002" else "xfa_input_type"
        )
        assert candidate["review_status"] == "review_required"
        assert candidate["widget_candidates"][0]["display_bbox"]

    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    field_args = [arg for candidate_id in values for arg in ("--field", candidate_id)]
    full_blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    full_blank_result = json.loads(full_blank.stdout)
    validate_contract(runtime_schema, full_blank_result)
    assert full_blank_result["status"] == "partial"
    assert {field["candidate_id"] for field in full_blank_result["fields"]} == set(candidates)
    unsupported_ids = {
        field["candidate_id"] for field in full_blank_result["fields"]
        if field["value_status"] == "unsupported"
    }
    exact_native_fallback_ids = {
        field["candidate_id"] for field in full_blank_result["fields"]
        if field["value_source_method"] == "native_pdf_value_v1"
        and candidates[field["candidate_id"]]["dataset_status"] == "ambiguous_name_candidates"
    }
    assert exact_native_fallback_ids
    assert all(next(item for item in full_blank_result["fields"]
                    if item["candidate_id"] == candidate_id)["binding_status_candidate"]
               == "native_candidate" for candidate_id in exact_native_fallback_ids)
    expected_unsupported_ids = {
        candidate_id for candidate_id, field in candidates.items()
        if field["candidate_role"] == "xfa_no_recognized_ui_control"
        or field["dataset_status"] == "ambiguous_name_candidates"
        or field["pdf_binding_status"] == "no_exact_native_field_path_candidate"
    } - exact_native_fallback_ids
    assert unsupported_ids == expected_unsupported_ids
    assert sum(field["value_status"] == "blank" for field in full_blank_result["fields"]) == (
        len(candidates) - len(expected_unsupported_ids)
    )
    assert all(field["value_status"] in {"blank", "unsupported"}
               for field in full_blank_result["fields"])

    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    assert {field["candidate_id"]: field["value_type_candidate"]
            for field in blank_result["fields"]} == {
        "xfa:00001": "text", "xfa:00002": "identifier",
    }

    request = ROOT / f"specs/examples/t2sch444-generic-fill.{language}.json"
    output = tmp_path / f"t2sch444-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values

    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule502_three_page_credit_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """Generic CRA-index intake roundtrips every uniquely bound Ontario credit field."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, _ = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH502",
    )
    manifest = manifests[language]
    pdf = pdfs[language]
    digest = manifest["sha256"]
    request = ROOT / f"specs/examples/t2sch502-generic-fill.{language}.json"
    values = json.loads(request.read_text(encoding="utf-8"))["values"]
    assert json.loads(request.read_text(encoding="utf-8"))["template_sha256"] == digest

    described = subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
         str(database), "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    description = json.loads(described.stdout)
    validate_contract(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-result.schema.json").read_text()
    ), description)
    document = description["documents"][0]
    assert document["identity"]["source_form_id"] == "T2SCH502"
    assert document["identity"]["source_language"] == language
    assert document["landing_evidence"][0]["purpose_candidate"] == manifest["purpose"]
    candidates = {field["candidate_id"]: field for field in document["field_candidates"]}
    assert len(candidates) == 72
    assert all(field["review_status"] == "review_required" for field in candidates.values())
    assert all(field["localization"]["language"] == language
               for field in candidates.values())
    expected_fill_ids = {
        candidate_id for candidate_id, field in candidates.items()
        if field["candidate_role"] == "xfa_ui_control_candidate"
        and field["pdf_binding_status"] == "unique_widget_path_candidate"
    }
    assert len(values) == 52
    assert set(values) == expected_fill_ids
    expected_labels = {
        "xfa:00001": "Corporation's name" if language == "en" else "Nom de la société",
        "xfa:00002": "Business number" if language == "en" else "Numéro d'entreprise",
        "xfa:00005": "Line 025" if language == "en" else "Ligne 025",
        "xfa:00012": "Amount 2A" if language == "en" else "Montant 2A",
        "xfa:00040": "Amount 2N" if language == "en" else "Montant 2N",
        "xfa:00043": "Line 100" if language == "en" else "Ligne 100",
        "xfa:00048": "Line 150" if language == "en" else "Ligne 150",
        "xfa:00057": "Amount 4A" if language == "en" else "Montant 4A",
        "xfa:00069": "Amount 5H" if language == "en" else "Montant 5H",
    }
    for candidate_id, label in expected_labels.items():
        field = candidates[candidate_id]
        assert label in field["localization"]["description_candidate"]
        assert field["localization"]["language"] == language
        assert field["review_status"] == "review_required"
        assert field["widget_candidates"][0]["binding_status"] == "unique_widget_path_candidate"
        assert field["widget_candidates"][0]["display_bbox"]
    assert {ref["identifier"] for ref in candidates["xfa:00005"]["printed_reference_candidates"]} >= {
        "025", "100", "120",
    }
    assert {candidates[cid]["value_type_candidate"] for cid in values} == {
        "text", "identifier", "decimal", "date",
    }
    assert candidates["xfa:00003"]["format_picture"] == "text{99999999}"
    assert {candidates[cid]["widget_candidates"][0]["page_index"] for cid in values} == {
        0, 1, 2,
    }

    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    field_args = [arg for candidate_id in values for arg in ("--field", candidate_id)]
    full_blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    full_blank_result = json.loads(full_blank.stdout)
    validate_contract(runtime_schema, full_blank_result)
    assert full_blank_result["status"] == "partial"
    assert {field["candidate_id"] for field in full_blank_result["fields"]} == set(candidates)
    assert sum(field["value_status"] == "blank" for field in full_blank_result["fields"]) == 52
    unsupported_ids = {
        field["candidate_id"] for field in full_blank_result["fields"]
        if field["value_status"] == "unsupported"
    }
    expected_unsupported_ids = {
        candidate_id for candidate_id, field in candidates.items()
        if field["candidate_role"] == "xfa_no_recognized_ui_control"
        or field["pdf_binding_status"] == "no_exact_native_field_path_candidate"
    }
    assert len(unsupported_ids) == 20
    assert unsupported_ids == expected_unsupported_ids

    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])

    output = tmp_path / f"t2sch502-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values

    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    result = json.loads(readback.stdout)
    validate_contract(runtime_schema, result)
    assert result["status"] == "partial"
    readback_fields = {field["candidate_id"]: field for field in result["fields"]}
    assert set(readback_fields) == set(candidates)
    assert {candidate_id: readback_fields[candidate_id]["value"]
            for candidate_id in values} == values
    assert {candidate_id for candidate_id, field in readback_fields.items()
            if field["value_status"] == "unsupported"} == unsupported_ids
    assert all(readback_fields[candidate_id]["evidence"][0]["bbox"]
               for candidate_id in values)
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule432_certificate_rows_roundtrip(tmp_path, monkeypatch, language):
    """Repeated certificate-number and amount rows work from generic PDF intake."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    source_dir = ROOT / f"data/sources/t2-indexed/T2SCH432/{language}"
    manifest_path = next(source_dir.glob("*.manifest.json"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = manifest_path.with_suffix("").with_suffix(".pdf")
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]
    database = tmp_path / f"t2sch432-{language}.sqlite"

    intake = subprocess.run(
        [sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(pdf),
         "--database", str(database), "--form-id", "T2SCH432", "--language", language,
         "--title", manifest["title"], "--landing-url", manifest["landing_url"]],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    intake_result = json.loads(intake.stdout)
    digest = intake_result["sha256"]
    assert digest == manifest["sha256"]
    assert (intake_result["page_count"], intake_result["xfa_field_count"]) == (1, 43)
    validate_contract(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-ingest-result.schema.json").read_text()
    ), intake_result)

    described = subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
         str(database), "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    description = json.loads(described.stdout)
    validate_contract(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-result.schema.json").read_text()
    ), description)
    document = description["documents"][0]
    assert document["identity"]["source_form_id"] == "T2SCH432"
    assert document["identity"]["source_language"] == language
    assert len(document["field_candidates"]) == 43

    def candidate(box: str, value_type: str, row: int | None = None) -> dict:
        matches = [field for field in document["field_candidates"]
                   if field["printed_identifier"] == box
                   and field["value_type_candidate"] == value_type
                   and (row is None or f".row{row}." in field["source_ref"].casefold())]
        assert len(matches) == 1, (box, value_type, row, [field["source_ref"] for field in matches])
        return matches[0]

    selected_candidates = [
        candidate("100", "identifier", 1), candidate("200", "decimal", 1),
        candidate("100", "identifier", 19), candidate("200", "decimal", 19),
        candidate("300", "decimal"),
    ]
    for field in selected_candidates:
        assert field["review_status"] == "review_required"
        assert field["localization"]["language"] == language
        assert field["localization"]["description_candidate"]
        assert field["pdf_binding_status"] == "unique_widget_path_candidate"
        assert field["widget_candidates"][0]["display_bbox"]
    assert "certificate number" in selected_candidates[0]["localization"]["description_candidate"].casefold() \
        if language == "en" else "numéro du certificat" in selected_candidates[0]["localization"]["description_candidate"].casefold()
    assert selected_candidates[0]["value_type_method"] == "xfa_certificate_number_label_v1"
    assert selected_candidates[2]["value_type_method"] == "xfa_certificate_number_label_v1"
    selected = [field["candidate_id"] for field in selected_candidates]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )

    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest,
         *(arg for field_id in selected for arg in ("--field", field_id))],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    blank_by_id = {field["candidate_id"]: field for field in blank_result["fields"]}
    assert all(field["value_status"] == "blank" and field["evidence"][0]["bbox"]
               for field in blank_by_id.values())

    values = dict(zip(selected, (
        "BC-CERT-0001", "1234.56", "BC-CERT-0019", "0.00", "1234.56",
    ), strict=True))
    request = tmp_path / f"t2sch432-{language}-fill.json"
    request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest, "values": values,
    }), encoding="utf-8")
    output = tmp_path / f"t2sch432-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values

    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest,
         *(arg for field_id in selected for arg in ("--field", field_id))],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    read_by_id = {field["candidate_id"]: field for field in read_result["fields"]}
    assert {field_id: field["value"] for field_id, field in read_by_id.items()} == values
    assert all(field["evidence"][0]["bbox"] for field in read_by_id.values())
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule16_intake_fill_readback(tmp_path, monkeypatch, language):
    """A current T2 schedule fills identity and a numbered amount without a semantic manifest."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    source_dir = ROOT / f"data/sources/t2-indexed/T2SCH16/{language}"
    manifest_path = next(source_dir.glob("*.manifest.json"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = manifest_path.with_suffix("").with_suffix(".pdf")
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]
    database = tmp_path / f"t2sch16-{language}.sqlite"

    intake = subprocess.run(
        [sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(pdf),
         "--database", str(database), "--form-id", "T2SCH16", "--language", language,
         "--title", manifest["title"], "--landing-url", manifest["landing_url"]],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    intake_result = json.loads(intake.stdout)
    digest = intake_result["sha256"]
    assert digest == manifest["sha256"]
    assert intake_result["xfa_field_count"] == 81
    validate_contract(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-ingest-result.schema.json").read_text()
    ), intake_result)

    described = subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
         str(database), "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    description = json.loads(described.stdout)
    validate_contract(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-result.schema.json").read_text()
    ), description)
    document = description["documents"][0]
    assert document["identity"]["source_form_id"] == "T2SCH16"
    assert document["identity"]["source_language"] == language
    assert len(document["field_candidates"]) == 81

    by_source = {field["source_ref"]: field for field in document["field_candidates"]}
    selected_candidates = [
        by_source["form1.Page1.Ident_bar.Corp_name"],
        by_source["form1.Page1.Ident_bar.BN"],
        by_source[
            "form1.Page1.Part1_content.Prt1_Tbl_sf.Table1.Row1.Amt_Ln_101"
        ],
    ]
    expected_types = ("text", "identifier", "decimal")
    for candidate, value_type in zip(selected_candidates, expected_types, strict=True):
        assert candidate["value_type_candidate"] == value_type
        assert candidate["review_status"] == "review_required"
        assert candidate["localization"]["language"] == language
        assert candidate["localization"]["description_candidate"]
        assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"
        assert candidate["widget_candidates"][0]["display_bbox"]
    selected = [field["candidate_id"] for field in selected_candidates]
    values = dict(zip(selected, (
        "Example Cooperative", "123456789RC0001", "1234.56",
    ), strict=True))
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )

    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest,
         *(arg for field_id in selected for arg in ("--field", field_id))],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" and field["evidence"][0]["bbox"]
               for field in blank_result["fields"])

    request = tmp_path / f"t2sch16-{language}-fill.json"
    request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest, "values": values,
    }), encoding="utf-8")
    output = tmp_path / f"t2sch16-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values

    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest,
         *(arg for field_id in selected for arg in ("--field", field_id))],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t5007_box10_box11_intake_fill_readback(
    tmp_path, monkeypatch, language,
):
    """A new official T1 supporting slip roundtrips from raw intake without a manifest."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    source = json.loads((ROOT / "data/sources/t5007/source.json").read_text(encoding="utf-8"))
    source_language = source["languages"][language]
    suffix = "e" if language == "en" else "f"
    pdf = ROOT / f"data/sources/t5007/t5007-fill-26{suffix}.pdf"
    landing_snapshot = ROOT / source_language["landing_snapshot_path"]
    landing_bytes = landing_snapshot.read_bytes()
    landing_html = landing_bytes.decode("utf-8")
    assert hashlib.sha256(landing_bytes).hexdigest() == source_language["landing_sha256"]
    assert source_language["purpose_candidate"] in unescape(landing_html)
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == source_language["pdf_sha256"]
    database = tmp_path / f"t5007-{language}.sqlite"

    intake = subprocess.run(
        [sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(pdf),
         "--database", str(database), "--form-id", "T5007", "--language", language,
         "--title", source_language["title"], "--landing-url", source_language["landing_url"]],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    intake_result = json.loads(intake.stdout)
    digest = intake_result["sha256"]
    assert digest == source_language["pdf_sha256"]
    assert intake_result["source_form_id"] == "T5007"
    assert intake_result["source_language"] == language
    assert intake_result["intake_status"] == "review_required"
    assert (intake_result["page_count"], intake_result["widget_count"],
            intake_result["xfa_field_count"]) == (2, 33, 41)
    validate_contract(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-ingest-result.schema.json").read_text()
    ), intake_result)

    described = subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
         str(database), "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    description = json.loads(described.stdout)
    validate_contract(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-result.schema.json").read_text()
    ), description)
    document = description["documents"][0]
    assert document["identity"]["source_form_id"] == "T5007"
    assert document["identity"]["source_language"] == language
    assert document["identity"]["source_title"] == source_language["title"]
    assert len(document["field_candidates"]) == 41

    selected = {}
    expected_phrases = {
        "10": ("workers' compensation benefits" if language == "en"
               else "indemnités pour accidents du travail"),
        "11": ("social assistance payments" if language == "en"
               else "prestations d'assistance sociale"),
    }
    for box in ("10", "11"):
        field = next(candidate for candidate in document["field_candidates"]
                     if candidate["printed_identifier"] == box
                     and candidate["value_type_candidate"] == "decimal"
                     and "slip1" in candidate["source_ref"].casefold())
        assert field["review_status"] == "review_required"
        assert field["localization"]["language"] == language
        assert expected_phrases[box] in field["localization"]["description_candidate"].casefold()
        assert field["pdf_binding_status"] == "unique_widget_path_candidate"
        assert field["widget_candidates"][0]["display_bbox"]
        selected[box] = field["candidate_id"]

    selected_ids = list(selected.values())
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", str(database),
         *(arg for field_id in selected_ids for arg in ("--field", field_id))],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    blank_fields = {field["candidate_id"]: field for field in blank_result["fields"]}
    assert set(blank_fields) == set(selected_ids)
    assert all(field["value_status"] == "blank" and field["evidence"][0]["bbox"]
               for field in blank_fields.values())

    values = {selected["10"]: "1234.56", selected["11"]: "0.00"}
    request_path = tmp_path / f"t5007-{language}-fill.json"
    request_path.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest, "values": values,
    }), encoding="utf-8")
    output_pdf = tmp_path / f"t5007-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(request_path),
         "--output", str(output_pdf)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values

    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output_pdf),
         "--database", str(database),
         *(arg for field_id in selected_ids for arg in ("--field", field_id))],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert read_result["document"]["template_sha256"] == digest
    observed = {field["candidate_id"]: field for field in read_result["fields"]}
    assert {field_id: field["value"] for field_id, field in observed.items()} == values
    assert all(field["value_status"] == "present" and field["evidence"][0]["bbox"]
               for field in observed.values())
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_manifest_free_t4_bilingual_slip_box_fill_readback(
    tmp_path, monkeypatch, capsys,
):
    """The indexed T4 slip roundtrips employer identity and income-box values."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, source, by_language = _harvest_pinned_bilingual_index_form(
        tmp_path, monkeypatch, capsys, ROOT / "data/sources/t1-inputs/t4/source.json",
    )
    localized = source["languages"]
    schemas = {
        name: json.loads((ROOT / f"cra_forms/schemas/generic-intake-{name}.schema.json").read_text())
        for name in ("ingest-result", "result", "runtime-result")
    }
    source_refs = {
        "employer_name": "form1.Page1.Slip1.EmployersName.Slip1EmployersName",
        "employer_account": "form1.Page1.Slip1.EmployersAccount.Slip1Box54",
        "employment_income": "form1.Page1.Slip1.Box14.Slip1Box14",
        "income_tax": "form1.Page1.Slip1.Box22.Slip1Box22",
    }
    expected_descriptions = {
        "en": {
            "employer_name": "Slip 1. Employer's name",
            "employer_account": "Slip 1. Box 54. Employer's account number.",
            "employment_income": "Slip 1. Box 14. Employment income.",
            "income_tax": "Slip 1. Box 22. Income tax deducted.",
        },
        "fr": {
            "employer_name": "Feuillet 1. Nom de l'employeur.",
            "employer_account": "Feuillet 1. Case 54. Numéro de compte de l'employeur.",
            "employment_income": "Feuillet 1. Case 14. Revenus d'emploi.",
            "income_tax": "Feuillet 1. Case 22. Impôt sur le revenu retenu.",
        },
    }
    expected_types = {
        "employer_name": "text", "employer_account": "text",
        "employment_income": "decimal", "income_tax": "decimal",
    }
    for language in ("en", "fr"):
        item = localized[language]
        selected = by_language[language]
        digest = item["pdf_sha256"]
        pdf = ROOT / item["pdf_path"]
        validate_contract(schemas["ingest-result"], selected["intake"])
        assert selected["landing_page_purpose_candidate"] == item["purpose_candidate"]
        described = subprocess.run(
            [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
             str(database), "--sha256", digest],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        description = json.loads(described.stdout)
        validate_contract(schemas["result"], description)
        document = description["documents"][0]
        assert document["identity"]["source_form_id"] == "T4"
        assert document["identity"]["source_language"] == language
        assert document["identity"]["source_title"] == item["title"]
        assert document["landing_evidence"][0]["purpose_candidate"] == item["purpose_candidate"]
        rules = document["pdf_rule_candidates"]
        income_phrases = {
            "en": "14 – Employment income – Enter on line 10100.",
            "fr": "14 – Revenus d'emploi – Inscrivez à la ligne 10100.",
        }
        income_rule = next(
            rule for rule in rules
            if income_phrases[language] in rule["text"]
        )
        assert income_rule["language"] == language
        assert income_rule["review_status"] == "review_required"
        assert income_rule["logic_status"] == "text_only"
        assert income_rule["bbox"]
        assert any(
            ref["kind_candidate"] == "line" and "10100" in ref["identifiers"]
            for ref in income_rule["printed_reference_candidates"]
        )
        candidates = {
            name: next(field for field in document["field_candidates"]
                       if field["source_ref"] == source_ref)
            for name, source_ref in source_refs.items()
        }
        for name, candidate in candidates.items():
            assert candidate["value_type_candidate"] == expected_types[name]
            assert candidate["printed_identifier"] == {
                "employer_name": None, "employer_account": "54",
                "employment_income": "14", "income_tax": "22",
            }[name]
            if name != "employer_name":
                assert candidate["identifier_kind"] == "box"
            assert candidate["review_status"] == "review_required"
            assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"
            assert candidate["localization"]["language"] == language
            assert candidate["localization"]["description_candidate"] == expected_descriptions[language][name]
            assert candidate["widget_candidates"][0]["display_bbox"]

        request = ROOT / f"specs/examples/t4-generic-fill.{language}.json"
        fill_request = json.loads(request.read_text(encoding="utf-8"))
        values = fill_request["values"]
        assert fill_request["template_sha256"] == digest
        assert {candidate["candidate_id"] for candidate in candidates.values()} == set(values)
        field_args = [arg for field_id in values for arg in ("--field", field_id)]
        blank = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
             "--database", str(database), "--template-sha256", digest, *field_args],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        blank_result = json.loads(blank.stdout)
        validate_contract(schemas["runtime-result"], blank_result)
        assert all(field["value_status"] == "blank" for field in blank_result["fields"])
        assert all(field["evidence"][0]["bbox"] for field in blank_result["fields"])

        output = tmp_path / f"t4-{language}-filled.pdf"
        filled = subprocess.run(
            [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
             "--database", str(database), "--request", str(request), "--output", str(output)],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        fill_result = json.loads(filled.stdout)
        validate_contract(schemas["runtime-result"], fill_result)
        assert {field["candidate_id"]: field["readback_value"]
                for field in fill_result["written"]} == values
        readback = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
             "--database", str(database), "--template-sha256", digest, *field_args],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        read_result = json.loads(readback.stdout)
        validate_contract(schemas["runtime-result"], read_result)
        assert {field["candidate_id"]: field["value"]
                for field in read_result["fields"]} == values
        assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_manifest_free_t4a_bilingual_slip_box_fill_readback(
    tmp_path, monkeypatch, capsys,
):
    """The indexed T4A slip roundtrips payer and its pension/tax amount boxes."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, source, by_language = _harvest_pinned_bilingual_index_form(
        tmp_path, monkeypatch, capsys, ROOT / "data/sources/t1-inputs/t4a/source.json",
    )
    schemas = {
        name: json.loads((ROOT / f"cra_forms/schemas/generic-intake-{name}.schema.json").read_text())
        for name in ("ingest-result", "result", "runtime-result")
    }
    # Exercise the additive migration path used by existing v18 intake databases.
    with sqlite3.connect(database) as db:
        db.execute("DROP TABLE intake_field_printed_references")
        db.execute(
            "DELETE FROM intake_schema_migrations "
            "WHERE migration_id='intake_field_printed_references_v1'"
        )
    source_refs = {
        "payer_name": "form1.Page1.Slip1.EmployersName.Slip1EmployersName",
        "pension_income": "form1.Page1.Slip1.Line16.Slip1Line16",
        "income_tax": "form1.Page1.Slip1.Line22.Slip1Line22",
    }
    descriptions = {
        "en": {
            "payer_name": "Slip 1. Payer's name.",
            "pension_income": "Slip 1. Box 016. Pension or superannuation – line 11500.",
            "income_tax": "Slip 1. Box 022. Income tax deducted – line 43700.",
        },
        "fr": {
            "payer_name": "Feuillet 1. Nom du payeur.",
            "pension_income": "Feuillet 1. Case 16. Prestations de retraite ou autres pensions – ligne 11500.",
            "income_tax": "Feuillet 1. Case 022. Impôt sur le revenu retenu – ligne 43700.",
        },
    }
    expected_types = {
        "payer_name": "text", "pension_income": "decimal",
        "income_tax": "decimal",
    }
    for language in ("en", "fr"):
        item = source["languages"][language]
        digest = item["pdf_sha256"]
        selected = by_language[language]
        validate_contract(schemas["ingest-result"], selected["intake"])
        assert selected["landing_page_purpose_candidate"] == item["purpose_candidate"]
        described = subprocess.run(
            [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
             str(database), "--sha256", digest],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        result = json.loads(described.stdout)
        validate_contract(schemas["result"], result)
        document = result["documents"][0]
        assert document["identity"]["source_form_id"] == "T4A"
        assert document["identity"]["source_language"] == language
        assert document["identity"]["source_title"] == item["title"]
        assert document["landing_evidence"][0]["purpose_candidate"] == item["purpose_candidate"]
        candidates = {
            name: next(field for field in document["field_candidates"]
                       if field["source_ref"] == source_ref)
            for name, source_ref in source_refs.items()
        }
        for name, candidate in candidates.items():
            assert candidate["value_type_candidate"] == expected_types[name]
            assert candidate["localization"]["language"] == language
            assert candidate["localization"]["description_candidate"] == descriptions[language][name]
            assert candidate["review_status"] == "review_required"
            assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"
            assert candidate["widget_candidates"][0]["display_bbox"]
        expected_references = {
            "payer_name": [],
            "pension_income": [
                {"reference_kind": "box", "identifier": "016" if language == "en" else "16"},
                {"reference_kind": "line", "identifier": "11500"},
            ],
            "income_tax": [
                {"reference_kind": "box", "identifier": "022"},
                {"reference_kind": "line", "identifier": "43700"},
            ],
        }
        for name, candidate in candidates.items():
            assert [
                {key: ref[key] for key in ("reference_kind", "identifier")}
                for ref in candidate["printed_reference_candidates"]
            ] == expected_references[name]
            assert all(ref["review_status"] == "review_required"
                       and ref["extraction_method"] == "field-accessible-label-box-line-reference-v1"
                       for ref in candidate["printed_reference_candidates"])
        request = ROOT / f"specs/examples/t4a-generic-fill.{language}.json"
        fill_request = json.loads(request.read_text(encoding="utf-8"))
        values = fill_request["values"]
        assert fill_request["template_sha256"] == digest
        assert {candidate["candidate_id"] for candidate in candidates.values()} == set(values)
        fields = [arg for field_id in values for arg in ("--field", field_id)]
        pdf = ROOT / item["pdf_path"]
        blank = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
             "--database", str(database), "--template-sha256", digest, *fields],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        blank_result = json.loads(blank.stdout)
        validate_contract(schemas["runtime-result"], blank_result)
        assert all(field["value_status"] == "blank" for field in blank_result["fields"])
        assert all(field["evidence"][0]["bbox"] for field in blank_result["fields"])
        output = tmp_path / f"t4a-{language}-filled.pdf"
        filled = subprocess.run(
            [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
             "--database", str(database), "--request", str(request), "--output", str(output)],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        fill_result = json.loads(filled.stdout)
        validate_contract(schemas["runtime-result"], fill_result)
        assert {field["candidate_id"]: field["readback_value"]
                for field in fill_result["written"]} == values
        readback = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
             "--database", str(database), "--template-sha256", digest, *fields],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        read_result = json.loads(readback.stdout)
        validate_contract(schemas["runtime-result"], read_result)
        assert {field["candidate_id"]: field["value"]
                for field in read_result["fields"]} == values
        assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
        read_by_id = {field["candidate_id"]: field for field in read_result["fields"]}
        for name, candidate in candidates.items():
            assert read_by_id[candidate["candidate_id"]]["printed_reference_candidates"] == (
                candidate["printed_reference_candidates"]
            )
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        for language, expected in (
            ("en", {"xfa:00004": [("box", "016"), ("line", "11500")],
                     "xfa:00005": [("box", "022"), ("line", "43700")]}),
            ("fr", {"xfa:00003": [("box", "16"), ("line", "11500")],
                     "xfa:00004": [("box", "022"), ("line", "43700")]}),
        ):
            digest = source["languages"][language]["pdf_sha256"]
            for candidate_id, references in expected.items():
                stored = db.execute(
                    "SELECT reference_kind,identifier FROM intake_field_printed_references "
                    "WHERE sha256=? AND candidate_id=? ORDER BY reference_index",
                    (digest, candidate_id),
                ).fetchall()
                assert stored == references


def test_manifest_free_t4e_bilingual_slip_box_fill_readback(
    tmp_path, monkeypatch, capsys,
):
    """The indexed T4E slip roundtrips benefits, withholding, and payer."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, source, by_language = _harvest_pinned_bilingual_index_form(
        tmp_path, monkeypatch, capsys, ROOT / "data/sources/t1-inputs/t4e/source.json",
    )
    schemas = {
        name: json.loads((ROOT / f"cra_forms/schemas/generic-intake-{name}.schema.json").read_text())
        for name in ("ingest-result", "result", "runtime-result")
    }
    source_refs = {
        "total_benefits": "form1.Page1.Slip1.Box14.Slip1Box14",
        "income_tax": "form1.Page1.Slip1.Box22.Slip1Box22",
        "payer_name": "form1.Page1.Slip1.PayersName.Slip1PayersName",
    }
    expected_descriptions = {
        "en": {
            "total_benefits": "Slip 1. Box 14. Total benefits paid.",
            "income_tax": "Slip 1. Box 22. Income tax deducted.",
            "payer_name": "Slip 1. Payer's name.",
        },
        "fr": {
            "total_benefits": "Feuillet 1. Case 14. Prestations totales versées.",
            "income_tax": "Feuillet 1. Case 22. Impôt sur le revenu retenu.",
            "payer_name": "Feuillet 1. Nom du payeur.",
        },
    }
    expected_values = {
        "en": {"xfa:00003": "1234.56", "xfa:00008": "80.00",
               "xfa:00024": "Example Employment Insurance Commission"},
        "fr": {"xfa:00003": "1234.56", "xfa:00008": "80.00",
               "xfa:00024": "Commission d'assurance-emploi Exemple"},
    }
    for language in ("en", "fr"):
        item = source["languages"][language]
        selected = by_language[language]
        digest = item["pdf_sha256"]
        validate_contract(schemas["ingest-result"], selected["intake"])
        assert selected["pdf_url"] == item["pdf_url"]
        assert selected["landing_page_purpose_candidate"] == item["purpose_candidate"]
        described = subprocess.run(
            [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
             str(database), "--sha256", digest],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        document = json.loads(described.stdout)["documents"][0]
        validate_contract(schemas["result"], json.loads(described.stdout))
        assert document["identity"]["source_form_id"] == "T4E"
        assert document["identity"]["source_language"] == language
        assert document["identity"]["source_title"] == item["title"]
        assert document["landing_evidence"][0]["purpose_candidate"] == item["purpose_candidate"]
        assert len(document["field_candidates"]) == 59
        candidates = {
            name: next(field for field in document["field_candidates"]
                       if field["source_ref"] == source_ref)
            for name, source_ref in source_refs.items()
        }
        for name, candidate in candidates.items():
            assert candidate["value_type_candidate"] == ("text" if name == "payer_name" else "decimal")
            assert candidate["localization"]["language"] == language
            assert candidate["localization"]["description_candidate"] == expected_descriptions[language][name]
            assert candidate["review_status"] == "review_required"
            assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"
            assert candidate["widget_candidates"][0]["display_bbox"]
        for name, box in (("total_benefits", "14"), ("income_tax", "22")):
            assert [
                (ref["reference_kind"], ref["identifier"])
                for ref in candidates[name]["printed_reference_candidates"]
            ] == [("box", box)]

        request = ROOT / f"specs/examples/t4e-generic-fill.{language}.json"
        fill_request = json.loads(request.read_text(encoding="utf-8"))
        values = fill_request["values"]
        assert fill_request["template_sha256"] == digest
        assert values == expected_values[language]
        field_args = [arg for field_id in values for arg in ("--field", field_id)]
        pdf = ROOT / item["pdf_path"]
        blank = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
             "--database", str(database), "--template-sha256", digest, *field_args],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        blank_result = json.loads(blank.stdout)
        validate_contract(schemas["runtime-result"], blank_result)
        assert all(field["value_status"] == "blank" for field in blank_result["fields"])
        assert all(field["evidence"][0]["bbox"] for field in blank_result["fields"])
        output = tmp_path / f"t4e-{language}-filled.pdf"
        filled = subprocess.run(
            [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
             "--database", str(database), "--request", str(request), "--output", str(output)],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        fill_result = json.loads(filled.stdout)
        validate_contract(schemas["runtime-result"], fill_result)
        assert {field["candidate_id"]: field["readback_value"]
                for field in fill_result["written"]} == values
        readback = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
             "--database", str(database), "--template-sha256", digest, *field_args],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        read_result = json.loads(readback.stdout)
        validate_contract(schemas["runtime-result"], read_result)
        assert {field["candidate_id"]: field["value"]
                for field in read_result["fields"]} == values
        assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_manifest_free_t5008_bilingual_transaction_slip_fill_readback(
    tmp_path, monkeypatch, capsys,
):
    """The indexed T5008 slip roundtrips security and disposition values."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, source, by_language = _harvest_pinned_bilingual_index_form(
        tmp_path, monkeypatch, capsys, ROOT / "data/sources/t1-inputs/t5008/source.json",
    )
    schemas = {
        name: json.loads((ROOT / f"cra_forms/schemas/generic-intake-{name}.schema.json").read_text())
        for name in ("ingest-result", "result", "runtime-result")
    }
    source_refs = {
        "quantity": "form1.Page1.Slip1.Box16.Slip1Box16",
        "security_id": "form1.Page1.Slip1.Box18.Slip1Box18",
        "cost": "form1.Page1.Slip1.Box20.Slip1Box20",
        "proceeds": "form1.Page1.Slip1.Box21.Slip1Box21",
    }
    expected_descriptions = {
        "en": {
            "quantity": "Slip 1. Box 16. Quantity of securities.",
            "security_id": "Slip 1. Box 18. ISIN/CUSIP number.",
            "cost": "Slip 1. Box 20. Cost or book value.",
            "proceeds": "Slip 1. Box 21. Proceeds of disposition or settlement amount.",
        },
        "fr": {
            "quantity": "Feuillet 1. Case 16. Quantité de titres.",
            "security_id": "Feuillet 1. Case 18. Numéro ISIN/CUSIP.",
            "cost": "Feuillet 1. Case 20. Coût ou valeur comptable.",
            "proceeds": "Feuillet 1. Case 21. Produits de disposition ou paiements.",
        },
    }
    expected_types = {
        "quantity": "decimal", "security_id": "text", "cost": "decimal", "proceeds": "decimal",
    }
    expected_boxes = {"quantity": "16", "security_id": "18", "cost": "20", "proceeds": "21"}
    for language in ("en", "fr"):
        item = source["languages"][language]
        selected = by_language[language]
        digest = item["pdf_sha256"]
        validate_contract(schemas["ingest-result"], selected["intake"])
        assert selected["pdf_url"] == item["pdf_url"]
        assert selected["landing_page_purpose_candidate"] == item["purpose_candidate"]
        described = subprocess.run(
            [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
             str(database), "--sha256", digest],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        result = json.loads(described.stdout)
        validate_contract(schemas["result"], result)
        document = result["documents"][0]
        assert document["identity"]["source_form_id"] == "T5008"
        assert document["identity"]["source_language"] == language
        assert document["identity"]["source_title"] == item["title"]
        assert document["landing_evidence"][0]["purpose_candidate"] == item["purpose_candidate"]
        assert len(document["field_candidates"]) == 59
        candidates = {
            name: next(field for field in document["field_candidates"]
                       if field["source_ref"] == source_ref)
            for name, source_ref in source_refs.items()
        }
        for name, candidate in candidates.items():
            assert candidate["value_type_candidate"] == expected_types[name]
            assert candidate["localization"]["language"] == language
            assert candidate["localization"]["description_candidate"] == expected_descriptions[language][name]
            assert candidate["review_status"] == "review_required"
            assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"
            assert candidate["widget_candidates"][0]["display_bbox"]
            assert [
                (ref["reference_kind"], ref["identifier"])
                for ref in candidate["printed_reference_candidates"]
            ] == [("box", expected_boxes[name])]

        duplicate_cost_fields = [
            field for field in document["field_candidates"]
            if ".Slip" in field["source_ref"] and ".Box20." in field["source_ref"]
        ]
        assert len(duplicate_cost_fields) == 3
        assert [field["source_ref"].split(".Box20.")[0] for field in duplicate_cost_fields] == [
            "form1.Page1.Slip1", "form1.Page1.Slip2", "form1.Page1.Slip3",
        ]

        request = ROOT / f"specs/examples/t5008-generic-fill.{language}.json"
        fill_request = json.loads(request.read_text(encoding="utf-8"))
        values = fill_request["values"]
        assert fill_request["template_sha256"] == digest
        slip_fields = {
            field["candidate_id"]: field for field in document["field_candidates"]
            if field["source_ref"].startswith("form1.Page1.Slip")
            and any(f".Box{box}." in field["source_ref"] for box in (16, 18, 20, 21))
        }
        slip1_fields = {
            candidate_id: field for candidate_id, field in slip_fields.items()
            if ".Slip1." in field["source_ref"]
        }
        assert set(slip1_fields) == set(values)
        assert len(slip_fields) == 12
        assert all(field["widget_candidates"][0]["display_bbox"]
                   and field["review_status"] == "review_required"
                   for field in slip_fields.values())
        field_args = [arg for field_id in slip_fields for arg in ("--field", field_id)]
        pdf = ROOT / item["pdf_path"]
        blank = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
             "--database", str(database), "--template-sha256", digest, *field_args],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        blank_result = json.loads(blank.stdout)
        validate_contract(schemas["runtime-result"], blank_result)
        assert all(field["value_status"] == "blank" for field in blank_result["fields"])
        assert all(field["evidence"][0]["bbox"] for field in blank_result["fields"])
        mirror_request = tmp_path / f"t5008-{language}-mirror-write.json"
        mirror_request.write_text(json.dumps({
            "schema_version": "1", "template_sha256": digest,
            "values": {"xfa:00029": "25.000"},
        }), encoding="utf-8")
        mirror_output = tmp_path / f"t5008-{language}-invalid-mirror-write.pdf"
        rejected_mirror_write = subprocess.run(
            [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
             "--database", str(database), "--request", str(mirror_request),
             "--output", str(mirror_output)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        assert rejected_mirror_write.returncode != 0
        assert "protected mirror" in (rejected_mirror_write.stdout + rejected_mirror_write.stderr)
        assert not mirror_output.exists()
        output = tmp_path / f"t5008-{language}-filled.pdf"
        filled = subprocess.run(
            [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
             "--database", str(database), "--request", str(request), "--output", str(output)],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        fill_result = json.loads(filled.stdout)
        validate_contract(schemas["runtime-result"], fill_result)
        assert {field["candidate_id"]: field["readback_value"]
                for field in fill_result["written"]} == values
        readback = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
             "--database", str(database), "--template-sha256", digest, *field_args],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        read_result = json.loads(readback.stdout)
        validate_contract(schemas["runtime-result"], read_result)
        expected_mirror_values = {}
        for field in slip_fields.values():
            box = next(box for box in expected_boxes.values()
                       if f".Box{box}." in field["source_ref"])
            name = next(name for name, expected_box in expected_boxes.items()
                        if expected_box == box)
            expected_mirror_values[field["candidate_id"]] = values[
                candidates[name]["candidate_id"]
            ]
        assert {field["candidate_id"]: field["value"]
                for field in read_result["fields"]} == expected_mirror_values

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2202_bilingual_student_tuition_certificate_roundtrip(
    tmp_path, monkeypatch, capsys, language,
):
    """Harvest T2202 and roundtrip student, session, and tuition inputs."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, source, by_language = _harvest_pinned_bilingual_index_form(
        tmp_path, monkeypatch, capsys, ROOT / "data/sources/t1-inputs/t2202/source.json",
    )
    item = source["languages"][language]
    selected = by_language[language]
    digest = item["pdf_sha256"]
    assert selected["pdf_url"] == item["pdf_url"]
    assert selected["landing_page_purpose_candidate"] == item["purpose_candidate"]
    intake_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-ingest-result.schema.json").read_text()
    )
    validate_contract(intake_schema, selected["intake"])
    assert selected["intake"]["xfa_field_count"] == 85

    described = subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
         str(database), "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    result = json.loads(described.stdout)
    result_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-result.schema.json").read_text()
    )
    validate_contract(result_schema, result)
    document = result["documents"][0]
    assert document["identity"]["source_form_id"] == "T2202"
    assert document["identity"]["source_language"] == language
    assert document["identity"]["source_title"] == item["title"]
    assert document["landing_evidence"][0]["purpose_candidate"] == item["purpose_candidate"]
    assert len(document["field_candidates"]) == 85
    rules = document["pdf_rule_candidates"]
    schedule_rules = {
        "en": (
            "Use this area to fill out your federal Schedule 11 and your provincial or territorial "
            "Schedule (S11), if applicable.", [4, 5],
        ),
        "fr": (
            "Utilisez cette section pour remplir votre annexe 11 fédérale, ainsi que votre annexe "
            "provinciale ou territoriale (S11), s'il y a lieu.", [26, 27],
        ),
    }
    for rule_language, (rule_text, _span_indices) in schedule_rules.items():
        rule = next(candidate for candidate in rules if candidate["text"] == rule_text)
        assert rule["language"] == rule_language
        source_text = " ".join(span["text"] for span in rule["source_spans"])
        assert " ".join(source_text.split()) == " ".join(rule_text.split())
        assert rule["bbox"]
        assert rule["review_status"] == "review_required"
        assert rule["logic_status"] == "text_only"
    transfer_phrases = {
        "en": "Fill out this area if you are transferring unused current year amounts to a designated individual.",
        "fr": "Remplissez cette section si vous transférez des montants non utilisés de l'année courante à une personne désignée.",
    }
    for rule_language, phrase in transfer_phrases.items():
        rule = next(candidate for candidate in rules if candidate["text"] == phrase)
        assert rule["language"] == rule_language
        assert len(rule["source_spans"]) >= 3
        assert rule["bbox"]
        assert rule["review_status"] == "review_required"
        assert rule["logic_status"] == "text_only"
    destinations = {
        (rule["language"], identifier)
        for rule in rules
        for reference in rule["printed_reference_candidates"]
        if reference["kind_candidate"] == "line"
        and reference["role_candidate"] == "destination"
        and reference["resolution_status"] == "unresolved"
        for identifier in reference["identifiers"]
    }
    assert destinations == {
        (rule_language, line)
        for rule_language in ("en", "fr")
        for line in ("32400", "36000", "58600", "59090")
    }

    boxes = {
        "year": ("xfa:00001", "form1.Page1.Part1_form.Year.Slip1Year", None),
        "institution": (
            "xfa:00002", "form1.Page1.Part1_form.Part1_Form.Part1_Name_Address.Part1_Name_Address", None,
        ),
        "program": (
            "xfa:00005", "form1.Page1.Part1_form.Part1_Form.Part1_box13.Part1_box13_nameProgram", "13",
        ),
        "student_number": (
            "xfa:00006", "form1.Page1.Part1_form.Part1_Form.Part1_box14.Part1_box14_StudentNumber", "14",
        ),
        "part_time_months": (
            "xfa:00015", "form1.Page1.Part1_form.Part1_Form.Part1_Table.Part1_session1.box21_row1", "21",
        ),
        "full_time_months": (
            "xfa:00016", "form1.Page1.Part1_form.Part1_Form.Part1_Table.Part1_session1.box22_row1", "22",
        ),
        "tuition": (
            "xfa:00017", "form1.Page1.Part1_form.Part1_Form.Part1_Table.Part1_session1.box23_row1", "23",
        ),
    }
    localized_descriptions = {
        "en": {
            "year": "Certificate 1. Year 4 digits.",
            "institution": "Certificate 1. Name and address of designated educational institution.",
            "program": "Certificate 1. Box 13. Name of program or course.",
            "student_number": "Certificate 1. Box 14. Student Number. Max 20 characters.",
            "part_time_months": "Certificate 1. Box 21. Number of months part-time. Session 1.",
            "full_time_months": "Certificate 1. Box 22. Number of months full-time. Session 1.",
            "tuition": "Certificate 1. Box 23. Eligible tuition fees, part-time and full-time. Session 1.",
        },
        "fr": {
            "year": "Certificat 1. Année 4 chiffres.",
            "institution": "Certificat 1. Nom et adresse de l'établissement d'enseignement.",
            "program": "Certificat 1. Case 13. Nom du programme ou du cours.",
            "student_number": "Certificat 1. Case 14. Numéro d'étudiant",
            "part_time_months": "Certificat 1. Case 21. Nombre de mois à temps partiel. Périodes d'études 1.",
            "full_time_months": "Certificat 1. Case 22. Nombre de mois à temps plein. Périodes d'études 1.",
            "tuition": "Certificat 1. Case 23. Frais de scolarité admissibles pour études à temps partiel et à temps plein. Périodes d'études 1.",
        },
    }
    by_ref = {field["source_ref"]: field for field in document["field_candidates"]}
    primary = {}
    expected_types = {
        "year": "text", "institution": "text", "program": "text", "student_number": "text",
        "part_time_months": "integer", "full_time_months": "integer", "tuition": "decimal",
    }
    for name, (candidate_id, source_ref, box) in boxes.items():
        field = by_ref[source_ref]
        assert field["candidate_id"] == candidate_id
        assert field["value_type_candidate"] == expected_types[name]
        assert field["localization"]["language"] == language
        assert field["localization"]["description_candidate"] == localized_descriptions[language][name]
        assert field["review_status"] == "review_required"
        assert field["pdf_binding_status"] == "unique_widget_path_candidate"
        assert field["widget_candidates"][0]["display_bbox"]
        if box:
            assert [(ref["reference_kind"], ref["identifier"])
                    for ref in field["printed_reference_candidates"]] == [("box", box)]
        primary[name] = field

    # The XFA SOM paths for these controls omit layout subforms present in
    # native PDF names. Intake may bind them only when the localized native
    # tooltip corroborates the same unique field leaf.
    corroborated_refs = (
        "form1.Page1.Part1_form.Part1_Form.Part1_15.Account_Number_RT1",
        "form1.Page1.Part1_form.Part1_Form.Part1_15.Account_Number_RT",
        "form1.Page1.Part1_form.Part1_Form.Part1_15.Account_Number_RT2",
        "form1.Page1.Part1_form.Part1_Form.Part1_box17.SIN",
        "form1.Page1.Part1_form.Part1_Form.Part1_Table.Part1_session1.Row1_Date_1",
        "form1.Page1.Part1_form.Part1_Form.Part1_Table.Part1_session1.Row1_Date_2",
    )
    corroborated = [by_ref[path] for path in corroborated_refs]
    assert [field["candidate_id"] for field in corroborated] == [
        "xfa:00007", "xfa:00008", "xfa:00009", "xfa:00012", "xfa:00013", "xfa:00014",
    ]
    assert all(field["pdf_binding_status"] == "unique_widget_path_candidate"
               for field in corroborated[3:])
    assert all(field["widget_candidates"][0]["display_bbox"]
               for field in corroborated[3:])
    assert all(field["pdf_binding_status"] == "unique_widget_path_candidate"
               for field in corroborated[:3])
    assert all(field["widget_candidates"][0]["display_bbox"]
               for field in corroborated[:3])
    sin = corroborated[3]
    primary.update({
        "account_number_first_nine": corroborated[0],
        "account_number_program": corroborated[1],
        "account_number_last_four": corroborated[2],
        "sin": sin,
        "session_1_from": corroborated[4],
        "session_1_to": corroborated[5],
    })
    assert sin["value_type_candidate"] == "identifier"
    assert sin["localization"]["description_candidate"] == (
        "Certificate 1. Box 17. Social insurance number. 9 digits."
        if language == "en" else "Certificat 1. Case 17. Numéro d'assurance sociale."
    )
    assert [primary[key]["value_type_candidate"] for key in (
        "sin", "session_1_from", "session_1_to",
    )] == ["identifier", "text", "text"]
    assert [primary[key]["localization"]["description_candidate"] for key in (
        "session_1_from", "session_1_to",
    )] == ([
        "Certificate 1. Box 19. From Date. Year 2 digits. Month 2 digits. Session 1.",
        "Certificate 1. Box 20. to Date. Year 2 digits. Month 2 digits. Session 1.",
    ] if language == "en" else [
        "Certificat 1. Case 19. Du jour. Année 4 chiffres. Mois 2 chiffres. Périodes d'études 1.",
        "Certificat 1. Case 20. Au jour. Année 4 chiffres. Mois 2 chiffres. Périodes d'études 1.",
    ])

    request = ROOT / f"specs/examples/t2202-generic-fill.{language}.json"
    fill_request = json.loads(request.read_text(encoding="utf-8"))
    values = fill_request["values"]
    assert fill_request["template_sha256"] == digest
    assert set(values) == {field["candidate_id"] for field in primary.values()}
    mirror_pairs = tuple(zip(
        (primary[key]["candidate_id"] for key in boxes),
        ("xfa:00036", "xfa:00037", "xfa:00040", "xfa:00041",
         "xfa:00050", "xfa:00051", "xfa:00052"),
    )) + (
        (primary["account_number_first_nine"]["candidate_id"], "xfa:00042"),
        (primary["account_number_program"]["candidate_id"], "xfa:00043"),
        (primary["account_number_last_four"]["candidate_id"], "xfa:00044"),
        (primary["sin"]["candidate_id"], "xfa:00047"),
        (primary["session_1_from"]["candidate_id"], "xfa:00048"),
        (primary["session_1_to"]["candidate_id"], "xfa:00049"),
    )
    mirror_ids = tuple(mirror_id for _, mirror_id in mirror_pairs)
    all_read_ids = tuple(values) + mirror_ids
    field_args = [arg for candidate_id in all_read_ids for arg in ("--field", candidate_id)]
    pdf = ROOT / item["pdf_path"]
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    validate_contract(runtime_schema, blank_result)
    blank_by_id = {field["candidate_id"]: field for field in blank_result["fields"]}
    assert all(blank_by_id[field_id]["value_status"] == "blank"
               for field_id in (*values, *mirror_ids))
    assert blank_by_id[primary["sin"]["candidate_id"]]["binding_status_candidate"] == "shared_candidate"
    assert all(field["evidence"][0]["display_bbox"] for field in blank_result["fields"])

    if language == "en":
        bad_mask_database = tmp_path / "t2202-sin-bad-mask.sqlite"
        with sqlite3.connect(database) as source_db, sqlite3.connect(bad_mask_database) as target_db:
            source_db.backup(target_db)
            target_db.execute(
                "UPDATE intake_xfa_fields SET format_picture='text{AAAAAAAAA}' "
                "WHERE sha256=? AND dataset_path_candidate='form1.SIN'",
                (digest,),
            )
        bad_mask_read = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
             "--database", str(bad_mask_database), "--template-sha256", digest,
             "--field", sin["candidate_id"]],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        bad_mask_result = json.loads(bad_mask_read.stdout)
        validate_contract(runtime_schema, bad_mask_result)
        assert bad_mask_result["fields"][0]["value_status"] == "unsupported"
        assert bad_mask_result["fields"][0]["binding_status_candidate"] == "duplicate_candidate"

    output = tmp_path / f"t2202-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    expected_values = dict(values)
    for primary_id, mirror_id in mirror_pairs:
        expected_values[mirror_id] = values[primary_id]
    read_by_id = {field["candidate_id"]: field for field in read_result["fields"]}
    assert {field_id: read_by_id[field_id]["value"] for field_id in expected_values} == expected_values
    assert read_by_id[primary["sin"]["candidate_id"]]["binding_status_candidate"] == "shared_candidate"

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_manifest_free_t4rif_bilingual_slip_box_fill_readback(
    tmp_path, monkeypatch, capsys,
):
    """The indexed T4RIF slip roundtrips payer and two RRIF income boxes."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, source, by_language = _harvest_pinned_bilingual_index_form(
        tmp_path, monkeypatch, capsys, ROOT / "data/sources/t1-inputs/t4rif/source.json",
    )
    schemas = {
        name: json.loads((ROOT / f"cra_forms/schemas/generic-intake-{name}.schema.json").read_text())
        for name in ("ingest-result", "result", "runtime-result")
    }
    source_refs = {
        "taxable_amount": "form1.Page1.Slip1.Background.Box16.Slip1Box16",
        "income_tax": "form1.Page1.Slip1.Background.Box28.Slip1Box28",
        "payer_name": "form1.Page1.Slip1.Background.Box60.Slip1Box60",
    }
    expected_descriptions = {
        "en": {
            "taxable_amount": "Slip 1. Box 16. Taxable amounts.",
            "income_tax": "Slip 1. Box 28. Income tax deducted.",
            "payer_name": "Slip 1. Box 60. Name of payer (carrier) of fund.",
        },
        "fr": {
            "taxable_amount": "Feuillet 1. Case 16. Montants imposables.",
            "income_tax": "Feuillet 1. Case 28. Impôt sur le revenu retenu.",
            "payer_name": "Feuillet 1. Case 60. Nom du payeur (émetteur) du fonds.",
        },
    }
    expected_types = {"taxable_amount": "decimal", "income_tax": "decimal", "payer_name": "text"}
    expected_refs = {
        "taxable_amount": [{"reference_kind": "box", "identifier": "16"}],
        "income_tax": [{"reference_kind": "box", "identifier": "28"}],
        "payer_name": [{"reference_kind": "box", "identifier": "60"}],
    }
    index_titles = {
        "en": "Statement of Income From a Registered Retirement Income Fund",
        "fr": "État du revenu provenant d'un fonds enregistré de revenu de retraite",
    }
    for language in ("en", "fr"):
        item = source["languages"][language]
        digest = item["pdf_sha256"]
        selected = by_language[language]
        validate_contract(schemas["ingest-result"], selected["intake"])
        assert selected["pdf_url"] == item["pdf_url"]
        assert selected["landing_page_purpose_candidate"] == item["purpose_candidate"]
        described = subprocess.run(
            [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
             str(database), "--sha256", digest],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        result = json.loads(described.stdout)
        validate_contract(schemas["result"], result)
        document = result["documents"][0]
        assert document["identity"]["source_form_id"] == "T4RIF"
        assert document["identity"]["source_language"] == language
        assert document["identity"]["source_title"] == index_titles[language]
        assert document["landing_evidence"][0]["purpose_candidate"] == item["purpose_candidate"]
        assert len(document["field_candidates"]) == 75
        candidates = {
            name: next(field for field in document["field_candidates"]
                       if field["source_ref"] == source_ref)
            for name, source_ref in source_refs.items()
        }
        for name, candidate in candidates.items():
            assert candidate["value_type_candidate"] == expected_types[name]
            assert candidate["localization"]["language"] == language
            assert candidate["localization"]["description_candidate"] == expected_descriptions[language][name]
            assert candidate["review_status"] == "review_required"
            assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"
            assert candidate["widget_candidates"][0]["display_bbox"]
            assert [
                {key: ref[key] for key in ("reference_kind", "identifier")}
                for ref in candidate["printed_reference_candidates"]
            ] == expected_refs[name]
        box16_copies = [
            field for field in document["field_candidates"]
            if field.get("printed_identifier") == "16"
            and ".Background.Box16." in field["source_ref"]
        ]
        assert len(box16_copies) == 3
        assert [field["source_ref"].split(".Background.")[0] for field in box16_copies] == [
            "form1.Page1.Slip1", "form1.Page1.Slip2", "form1.Page1.Slip3",
        ]

        request = ROOT / f"specs/examples/t4rif-generic-fill.{language}.json"
        fill_request = json.loads(request.read_text(encoding="utf-8"))
        values = fill_request["values"]
        assert fill_request["template_sha256"] == digest
        assert {candidate["candidate_id"] for candidate in candidates.values()} == set(values)
        field_args = [arg for field_id in values for arg in ("--field", field_id)]
        pdf = ROOT / item["pdf_path"]
        blank = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
             "--database", str(database), "--template-sha256", digest, *field_args],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        blank_result = json.loads(blank.stdout)
        validate_contract(schemas["runtime-result"], blank_result)
        assert all(field["value_status"] == "blank" for field in blank_result["fields"])
        assert all(field["evidence"][0]["bbox"] for field in blank_result["fields"])
        output = tmp_path / f"t4rif-{language}-filled.pdf"
        filled = subprocess.run(
            [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
             "--database", str(database), "--request", str(request), "--output", str(output)],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        fill_result = json.loads(filled.stdout)
        validate_contract(schemas["runtime-result"], fill_result)
        assert {field["candidate_id"]: field["readback_value"]
                for field in fill_result["written"]} == values
        readback = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
             "--database", str(database), "--template-sha256", digest, *field_args],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        read_result = json.loads(readback.stdout)
        validate_contract(schemas["runtime-result"], read_result)
        read_by_id = {field["candidate_id"]: field for field in read_result["fields"]}
        assert {field_id: field["value"] for field_id, field in read_by_id.items()} == values
        for name, candidate in candidates.items():
            assert read_by_id[candidate["candidate_id"]]["printed_reference_candidates"] == (
                candidate["printed_reference_candidates"]
            )
            assert read_by_id[candidate["candidate_id"]]["evidence"][0]["bbox"]

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_manifest_free_t3_bilingual_slip_box_fill_readback(
    tmp_path, monkeypatch, capsys,
):
    """The indexed T3 slip roundtrips trust identity and two dividend amounts."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, source, by_language = _harvest_pinned_bilingual_index_form(
        tmp_path, monkeypatch, capsys, ROOT / "data/sources/t1-inputs/t3/source.json",
    )
    schemas = {
        name: json.loads((ROOT / f"cra_forms/schemas/generic-intake-{name}.schema.json").read_text())
        for name in ("ingest-result", "result", "runtime-result")
    }
    source_refs = {
        "eligible_dividend_actual": "form1.Page1.Slip1.Boxes.Box49.Slip1Box49",
        "eligible_dividend_taxable": "form1.Page1.Slip1.Boxes.Box50.Slip1Box50",
        "trust_name": "form1.Page1.Slip1.TrustName.Slip1TrustName",
    }
    expected_descriptions = {
        "en": {
            "eligible_dividend_actual": "Slip 1. Box 49. Actual amount of eligible dividends.",
            "eligible_dividend_taxable": "Slip 1. Box 50. Taxable amount of eligible dividends.",
            "trust_name": "Slip 1. Trust's name and address.",
        },
        "fr": {
            "eligible_dividend_actual": "Feuillet 1. Case 49. Montant réel des dividendes déterminés.",
            "eligible_dividend_taxable": "Feuillet 1. Case 50. Montant imposable des dividendes déterminés.",
            "trust_name": "Feuillet 1. Nom et adresse de la fiducie.",
        },
    }
    expected_types = {
        "eligible_dividend_actual": "decimal",
        "eligible_dividend_taxable": "decimal",
        "trust_name": "text",
    }
    expected_refs = {
        "eligible_dividend_actual": [{"reference_kind": "box", "identifier": "49"}],
        "eligible_dividend_taxable": [{"reference_kind": "box", "identifier": "50"}],
        "trust_name": [],
    }
    index_titles = {
        "en": "Statement of Trust Income Allocations and Designations",
        "fr": "État des revenus de fiducie (répartitions et attributions)",
    }
    for language in ("en", "fr"):
        item = source["languages"][language]
        digest = item["pdf_sha256"]
        selected = by_language[language]
        validate_contract(schemas["ingest-result"], selected["intake"])
        assert selected["pdf_url"] == item["pdf_url"]
        assert selected["landing_page_purpose_candidate"] == item["purpose_candidate"]
        described = subprocess.run(
            [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
             str(database), "--sha256", digest],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        result = json.loads(described.stdout)
        validate_contract(schemas["result"], result)
        document = result["documents"][0]
        assert document["identity"]["source_form_id"] == "T3"
        assert document["identity"]["source_language"] == language
        assert document["identity"]["source_title"] == index_titles[language]
        assert document["landing_evidence"][0]["purpose_candidate"] == item["purpose_candidate"]
        candidates = {
            name: next(field for field in document["field_candidates"]
                       if field["source_ref"] == source_ref)
            for name, source_ref in source_refs.items()
        }
        for name, candidate in candidates.items():
            assert candidate["value_type_candidate"] == expected_types[name]
            assert candidate["localization"]["language"] == language
            assert candidate["localization"]["description_candidate"] == expected_descriptions[language][name]
            assert candidate["review_status"] == "review_required"
            assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"
            assert candidate["widget_candidates"][0]["display_bbox"]
            assert [
                {key: ref[key] for key in ("reference_kind", "identifier")}
                for ref in candidate["printed_reference_candidates"]
            ] == expected_refs[name]

        request = ROOT / f"specs/examples/t3-generic-fill.{language}.json"
        fill_request = json.loads(request.read_text(encoding="utf-8"))
        values = fill_request["values"]
        assert fill_request["template_sha256"] == digest
        assert {candidate["candidate_id"] for candidate in candidates.values()} == set(values)
        field_args = [arg for field_id in values for arg in ("--field", field_id)]
        pdf = ROOT / item["pdf_path"]
        blank = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
             "--database", str(database), "--template-sha256", digest, *field_args],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        blank_result = json.loads(blank.stdout)
        validate_contract(schemas["runtime-result"], blank_result)
        assert all(field["value_status"] == "blank" for field in blank_result["fields"])
        assert all(field["evidence"][0]["bbox"] for field in blank_result["fields"])
        output = tmp_path / f"t3-{language}-filled.pdf"
        filled = subprocess.run(
            [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
             "--database", str(database), "--request", str(request), "--output", str(output)],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        fill_result = json.loads(filled.stdout)
        validate_contract(schemas["runtime-result"], fill_result)
        assert {field["candidate_id"]: field["readback_value"]
                for field in fill_result["written"]} == values
        readback = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
             "--database", str(database), "--template-sha256", digest, *field_args],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        read_result = json.loads(readback.stdout)
        validate_contract(schemas["runtime-result"], read_result)
        read_by_id = {field["candidate_id"]: field for field in read_result["fields"]}
        assert {field_id: field["value"] for field_id, field in read_by_id.items()} == values
        for name, candidate in candidates.items():
            assert read_by_id[candidate["candidate_id"]]["printed_reference_candidates"] == (
                candidate["printed_reference_candidates"]
            )
            assert read_by_id[candidate["candidate_id"]]["evidence"][0]["bbox"]

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_manifest_free_t5_bilingual_slip_box_fill_readback(
    tmp_path, monkeypatch, capsys,
):
    """The indexed T5 slip roundtrips interest, recipient ID, and payer in Slip 1."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, source, by_language = _harvest_pinned_bilingual_index_form(
        tmp_path, monkeypatch, capsys, ROOT / "data/sources/t1-inputs/t5/source.json",
    )
    schemas = {
        name: json.loads((ROOT / f"cra_forms/schemas/generic-intake-{name}.schema.json").read_text())
        for name in ("ingest-result", "result", "runtime-result")
    }
    source_refs = {
        "interest": "form1.Page1.Slip1.Box13.Slip1Box13",
        "recipient_id": "form1.Page1.Slip1.Box22.Slip1Box22",
        "payer_name": "form1.Page1.Slip1.PayersName.Slip1PayersName",
    }
    expected_descriptions = {
        "en": {
            "interest": "Slip 1. Box 13. Interest from Canadian sources.",
            "recipient_id": "Slip 1. Box 22. Recipient identification number.",
            "payer_name": "Slip 1. Payer's name and address.",
        },
        "fr": {
            "interest": "Feuillet 1. Case 13. Intérêts de source canadienne.",
            "recipient_id": "Feuillet 1. Case 22. Numéro d'identification du bénéficiaire",
            "payer_name": "Feuillet 1. Nom et adresse du payeur",
        },
    }
    expected_types = {"interest": "decimal", "recipient_id": "text", "payer_name": "text"}
    expected_refs = {
        "interest": [{"reference_kind": "box", "identifier": "13"}],
        "recipient_id": [{"reference_kind": "box", "identifier": "22"}],
        "payer_name": [],
    }
    index_titles = {
        "en": "Statement of Investment Income",
        "fr": "État des revenus de placements",
    }
    for language in ("en", "fr"):
        item = source["languages"][language]
        digest = item["pdf_sha256"]
        selected = by_language[language]
        validate_contract(schemas["ingest-result"], selected["intake"])
        assert selected["landing_page_purpose_candidate"] == item["purpose_candidate"]
        described = subprocess.run(
            [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
             str(database), "--sha256", digest],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        result = json.loads(described.stdout)
        validate_contract(schemas["result"], result)
        document = result["documents"][0]
        assert document["identity"]["source_form_id"] == "T5"
        assert document["identity"]["source_language"] == language
        assert document["identity"]["source_title"] == index_titles[language]
        assert document["landing_evidence"][0]["purpose_candidate"] == item["purpose_candidate"]
        candidates = {
            name: next(field for field in document["field_candidates"]
                       if field["source_ref"] == source_ref)
            for name, source_ref in source_refs.items()
        }
        for name, candidate in candidates.items():
            assert candidate["value_type_candidate"] == expected_types[name]
            assert candidate["localization"]["language"] == language
            assert candidate["localization"]["description_candidate"] == expected_descriptions[language][name]
            assert candidate["review_status"] == "review_required"
            assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"
            assert candidate["widget_candidates"][0]["display_bbox"]
            assert [
                {key: ref[key] for key in ("reference_kind", "identifier")}
                for ref in candidate["printed_reference_candidates"]
            ] == expected_refs[name]

        request = ROOT / f"specs/examples/t5-generic-fill.{language}.json"
        fill_request = json.loads(request.read_text(encoding="utf-8"))
        values = fill_request["values"]
        assert fill_request["template_sha256"] == digest
        assert {candidate["candidate_id"] for candidate in candidates.values()} == set(values)
        field_args = [arg for field_id in values for arg in ("--field", field_id)]
        pdf = ROOT / item["pdf_path"]
        blank = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
             "--database", str(database), "--template-sha256", digest, *field_args],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        blank_result = json.loads(blank.stdout)
        validate_contract(schemas["runtime-result"], blank_result)
        assert all(field["value_status"] == "blank" for field in blank_result["fields"])
        assert all(field["evidence"][0]["bbox"] for field in blank_result["fields"])
        output = tmp_path / f"t5-{language}-filled.pdf"
        filled = subprocess.run(
            [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
             "--database", str(database), "--request", str(request), "--output", str(output)],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        fill_result = json.loads(filled.stdout)
        validate_contract(schemas["runtime-result"], fill_result)
        written = {field["candidate_id"]: field for field in fill_result["written"]}
        assert {field_id: field["readback_value"] for field_id, field in written.items()} == values
        assert len(written["xfa:00007"]["shared_dataset_pdf_field_names"]) == 3
        readback = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
             "--database", str(database), "--template-sha256", digest, *field_args],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        read_result = json.loads(readback.stdout)
        validate_contract(schemas["runtime-result"], read_result)
        read_by_id = {field["candidate_id"]: field for field in read_result["fields"]}
        assert {field_id: field["value"] for field_id, field in read_by_id.items()} == values
        for name, candidate in candidates.items():
            assert read_by_id[candidate["candidate_id"]]["printed_reference_candidates"] == (
                candidate["printed_reference_candidates"]
            )
            assert read_by_id[candidate["candidate_id"]]["evidence"][0]["bbox"]

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_manifest_free_t4rsp_bilingual_slip_box_fill_readback(
    tmp_path, monkeypatch, capsys,
):
    """The indexed T4RSP slip roundtrips payer and two Slip 1 amount boxes."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, source, by_language = _harvest_pinned_bilingual_index_form(
        tmp_path, monkeypatch, capsys, ROOT / "data/sources/t1-inputs/t4rsp/source.json",
    )
    schemas = {
        name: json.loads((ROOT / f"cra_forms/schemas/generic-intake-{name}.schema.json").read_text())
        for name in ("ingest-result", "result", "runtime-result")
    }
    source_refs = {
        "withdrawal": "form1.Page1.Slip1.Background.Box22.Slip1Box22",
        "income_tax": "form1.Page1.Slip1.Background.Box30.Slip1Box30",
        "payer_name": "form1.Page1.Slip1.Background.Box60.Slip1Box60",
    }
    expected_descriptions = {
        "en": {
            "withdrawal": "Slip 1. Box 22. Withdrawal and commutation payments.",
            "income_tax": "Slip 1. Box 30. Income tax deducted.",
            "payer_name": "Slip 1. Box 60. Name of payer or issuer of plan.",
        },
        "fr": {
            "withdrawal": "Feuillet 1. Case 22. Retrait et paiements de conversion.",
            "income_tax": "Feuillet 1. Case 30. Impôt sur le revenu retenu.",
            "payer_name": "Feuillet 1. Case 60. Nom du payeur, émetteur du régime.",
        },
    }
    expected_types = {"withdrawal": "decimal", "income_tax": "decimal", "payer_name": "text"}
    index_titles = {
        "en": "Statement of RRSP Income",
        "fr": "État du revenu provenant d'un REER",
    }
    expected_refs = {
        "withdrawal": [{"reference_kind": "box", "identifier": "22"}],
        "income_tax": [{"reference_kind": "box", "identifier": "30"}],
        "payer_name": [{"reference_kind": "box", "identifier": "60"}],
    }
    for language in ("en", "fr"):
        item = source["languages"][language]
        digest = item["pdf_sha256"]
        selected = by_language[language]
        validate_contract(schemas["ingest-result"], selected["intake"])
        assert selected["landing_page_purpose_candidate"] == item["purpose_candidate"]
        described = subprocess.run(
            [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
             str(database), "--sha256", digest],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        result = json.loads(described.stdout)
        validate_contract(schemas["result"], result)
        document = result["documents"][0]
        assert document["identity"]["source_form_id"] == "T4RSP"
        assert document["identity"]["source_language"] == language
        assert document["identity"]["source_title"] == index_titles[language]
        assert document["landing_evidence"][0]["purpose_candidate"] == item["purpose_candidate"]
        candidates = {
            name: next(field for field in document["field_candidates"]
                       if field["source_ref"] == source_ref)
            for name, source_ref in source_refs.items()
        }
        for name, candidate in candidates.items():
            assert candidate["value_type_candidate"] == expected_types[name]
            assert candidate["localization"]["language"] == language
            assert candidate["localization"]["description_candidate"] == expected_descriptions[language][name]
            assert candidate["review_status"] == "review_required"
            assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"
            assert candidate["widget_candidates"][0]["display_bbox"]
            assert [
                {key: ref[key] for key in ("reference_kind", "identifier")}
                for ref in candidate["printed_reference_candidates"]
            ] == expected_refs[name]

        request = ROOT / f"specs/examples/t4rsp-generic-fill.{language}.json"
        fill_request = json.loads(request.read_text(encoding="utf-8"))
        values = fill_request["values"]
        assert fill_request["template_sha256"] == digest
        assert {candidate["candidate_id"] for candidate in candidates.values()} == set(values)
        field_args = [arg for field_id in values for arg in ("--field", field_id)]
        pdf = ROOT / item["pdf_path"]
        blank = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
             "--database", str(database), "--template-sha256", digest, *field_args],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        blank_result = json.loads(blank.stdout)
        validate_contract(schemas["runtime-result"], blank_result)
        assert all(field["value_status"] == "blank" for field in blank_result["fields"])
        assert all(field["evidence"][0]["bbox"] for field in blank_result["fields"])
        output = tmp_path / f"t4rsp-{language}-filled.pdf"
        filled = subprocess.run(
            [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
             "--database", str(database), "--request", str(request), "--output", str(output)],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        fill_result = json.loads(filled.stdout)
        validate_contract(schemas["runtime-result"], fill_result)
        assert {field["candidate_id"]: field["readback_value"]
                for field in fill_result["written"]} == values
        readback = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
             "--database", str(database), "--template-sha256", digest, *field_args],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        read_result = json.loads(readback.stdout)
        validate_contract(schemas["runtime-result"], read_result)
        read_by_id = {field["candidate_id"]: field for field in read_result["fields"]}
        assert {field_id: field["value"] for field_id, field in read_by_id.items()} == values
        for name, candidate in candidates.items():
            assert read_by_id[candidate["candidate_id"]]["printed_reference_candidates"] == (
                candidate["printed_reference_candidates"]
            )
            assert read_by_id[candidate["candidate_id"]]["evidence"][0]["bbox"]

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_manifest_free_t4fhsa_bilingual_contribution_withdrawal_fill_readback(
    tmp_path, monkeypatch, capsys,
):
    """The indexed T4FHSA slip roundtrips issuer, contribution, withdrawal, and tax boxes."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, source, by_language = _harvest_pinned_bilingual_index_form(
        tmp_path, monkeypatch, capsys, ROOT / "data/sources/t1-inputs/t4fhsa/source.json",
    )
    schemas = {
        name: json.loads((ROOT / f"cra_forms/schemas/generic-intake-{name}.schema.json").read_text())
        for name in ("ingest-result", "result", "runtime-result")
    }
    source_refs = {
        "contributions": "form1.Page1.Slip1.Background.Box18.Slip1Box18",
        "qualifying_withdrawals": "form1.Page1.Slip1.Background.Box20.Slip1Box20",
        "income_tax": "form1.Page1.Slip1.Background.Box30.Slip1Box30",
        "issuer_name": "form1.Page1.Slip1.Background.Box60.Slip1Box60",
    }
    expected_descriptions = {
        "en": {
            "contributions": "Slip 1. Box 18. Contributions.",
            "qualifying_withdrawals": "Slip 1. Box 20. Qualifying withdrawals.",
            "income_tax": "Slip 1. Box 30. Income tax deducted.",
            "issuer_name": "Slip 1. Box 60. Name of payer (issuer) of plan.",
        },
        "fr": {
            "contributions": "Feuillet 1. Case 18. Cotisations.",
            "qualifying_withdrawals": "Feuillet 1. Case 20. Retraits admissibles.",
            "income_tax": "Feuillet 1. Case 30. Impôt sur le revenu retenu.",
            "issuer_name": "Feuillet 1. Case 60. Nom du payeur (émetteur) du régime.",
        },
    }
    expected_types = {
        "contributions": "decimal", "qualifying_withdrawals": "decimal",
        "income_tax": "decimal", "issuer_name": "text",
    }
    for language in ("en", "fr"):
        item = source["languages"][language]
        digest = item["pdf_sha256"]
        selected = by_language[language]
        validate_contract(schemas["ingest-result"], selected["intake"])
        assert selected["landing_page_purpose_candidate"] is None
        purpose_evidence = selected["purpose_evidence_candidates"]
        assert len(purpose_evidence) == 1
        assert purpose_evidence[0]["source_role"] == "supporting_cra_source"
        assert purpose_evidence[0]["source_url"] == (
            json.loads((ROOT / f"data/sources/t4fhsa/t4fhsa-fill-25{('e' if language == 'en' else 'f')}.manifest.json")
            .read_text(encoding="utf-8"))["localization_sources"][0]["source_url"]
        )
        purpose_manifest = json.loads(
            (ROOT / f"data/sources/t4fhsa/t4fhsa-fill-25{('e' if language == 'en' else 'f')}.manifest.json")
            .read_text(encoding="utf-8")
        )
        expected_purpose = purpose_manifest["localization_sources"][0]["source_text"]
        assert purpose_evidence[0]["purpose_candidate"] == expected_purpose
        assert purpose_evidence[0]["source_sha256"] == (
            purpose_manifest["localization_sources"][0]["source_sha256"]
        )
        assert purpose_evidence[0]["review_status"] == "review_required"
        described = subprocess.run(
            [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
             str(database), "--sha256", digest],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        result = json.loads(described.stdout)
        validate_contract(schemas["result"], result)
        document = result["documents"][0]
        assert document["identity"]["source_form_id"] == "T4FHSA"
        assert document["identity"]["source_language"] == language
        assert document["identity"]["source_title"] == item["title"]
        assert document["purpose_evidence_candidates"] == purpose_evidence
        candidates = {
            name: next(field for field in document["field_candidates"]
                       if field["source_ref"] == source_ref)
            for name, source_ref in source_refs.items()
        }
        for name, candidate in candidates.items():
            assert candidate["value_type_candidate"] == expected_types[name]
            assert candidate["localization"]["language"] == language
            assert candidate["localization"]["description_candidate"] == expected_descriptions[language][name]
            assert candidate["review_status"] == "review_required"
            assert candidate["widget_candidates"][0]["display_bbox"]
            assert [
                (reference["reference_kind"], reference["identifier"])
                for reference in candidate["printed_reference_candidates"]
            ] == [("box", {"contributions": "18", "qualifying_withdrawals": "20",
                           "income_tax": "30", "issuer_name": "60"}[name])]
        request = ROOT / f"specs/examples/t4fhsa-generic-fill.{language}.json"
        fill_request = json.loads(request.read_text(encoding="utf-8"))
        values = fill_request["values"]
        assert fill_request["template_sha256"] == digest
        assert {candidate["candidate_id"] for candidate in candidates.values()} == set(values)
        field_args = [arg for field_id in values for arg in ("--field", field_id)]
        pdf = ROOT / item["pdf_path"]
        blank = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
             "--database", str(database), "--template-sha256", digest, *field_args],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        blank_result = json.loads(blank.stdout)
        validate_contract(schemas["runtime-result"], blank_result)
        assert all(field["value_status"] == "blank" for field in blank_result["fields"])
        output = tmp_path / f"t4fhsa-{language}-filled.pdf"
        filled = subprocess.run(
            [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
             "--database", str(database), "--request", str(request), "--output", str(output)],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        fill_result = json.loads(filled.stdout)
        validate_contract(schemas["runtime-result"], fill_result)
        assert {field["candidate_id"]: field["readback_value"]
                for field in fill_result["written"]} == values
        readback = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
             "--database", str(database), "--template-sha256", digest, *field_args],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        read_result = json.loads(readback.stdout)
        validate_contract(schemas["runtime-result"], read_result)
        assert {field["candidate_id"]: field["value"]
                for field in read_result["fields"]} == values
        assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
        read_by_id = {field["candidate_id"]: field for field in read_result["fields"]}
        for name, candidate in candidates.items():
            assert read_by_id[candidate["candidate_id"]]["printed_reference_candidates"] == (
                candidate["printed_reference_candidates"]
            )
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_manifest_free_t2201_bilingual_identity_fill_readback(
    tmp_path, monkeypatch, capsys,
):
    """The indexed T1 supporting form resolves bilingual identity fields without a manifest."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, source, by_language = _harvest_pinned_bilingual_index_form(
        tmp_path, monkeypatch, capsys,
        ROOT / "data/sources/t1-supporting/t2201/source.json",
    )
    localized = source["languages"]

    schemas = {
        name: json.loads((ROOT / f"cra_forms/schemas/generic-intake-{name}.schema.json").read_text())
        for name in ("ingest-result", "result", "runtime-result")
    }
    source_refs = {
        "first_name": "form1.Page1_PartA1.PartA_Q1_sf.PartA_Q1_FirstName",
        "last_name": "form1.Page1_PartA1.PartA_Q1_sf.PartA_Q1_LastName",
        "city": "form1.Page1_PartA1.PartA_Q1_sf.PartA_Q1_City",
    }
    descriptions = {
        "en": {
            "first_name": "Person with the disability. First name.",
            "last_name": "Person with the disability. Last name.",
            "city": "Person with the disability. City.",
        },
        "fr": {
            "first_name": "Personne handicapée. Prénom.",
            "last_name": "Personne handicapée. Nom de famille.",
            "city": "Personne handicapée. Ville.",
        },
    }
    for language in ("en", "fr"):
        item = localized[language]
        selected = by_language[language]
        digest = item["pdf_sha256"]
        pdf = ROOT / item["pdf_path"]
        assert selected["pdf_url"] == item["pdf_url"]
        assert selected["intake"]["sha256"] == digest
        assert selected["intake"]["source_title"] == item["title"]
        assert selected["landing_page_purpose_candidate"] == item["purpose_candidate"]
        validate_contract(schemas["ingest-result"], selected["intake"])

        described = subprocess.run(
            [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
             str(database), "--sha256", digest],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        description = json.loads(described.stdout)
        validate_contract(schemas["result"], description)
        document = description["documents"][0]
        assert document["identity"]["source_form_id"] == "T2201"
        assert document["identity"]["source_language"] == language
        assert document["identity"]["source_title"] == item["title"]
        assert document["landing_evidence"][0]["purpose_candidate"] == item["purpose_candidate"]
        candidates = {
            name: next(field for field in document["field_candidates"]
                       if field["source_ref"] == source_ref)
            for name, source_ref in source_refs.items()
        }
        values_by_name = {
            "first_name": "Alex", "last_name": "Example", "city": "Ottawa",
        }
        for name, candidate in candidates.items():
            assert candidate["value_type_candidate"] == "text"
            assert candidate["review_status"] == "review_required"
            assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"
            assert candidate["localization"]["language"] == language
            assert candidate["localization"]["description_candidate"] == descriptions[language][name]
            assert candidate["widget_candidates"][0]["display_bbox"]
        values = {candidates[name]["candidate_id"]: value
                  for name, value in values_by_name.items()}
        request = ROOT / f"specs/examples/t2201-generic-fill.{language}.json"
        pinned_request = json.loads(request.read_text(encoding="utf-8"))
        assert pinned_request == {
            "schema_version": "1", "template_sha256": digest, "values": values,
        }
        fields = [candidate["candidate_id"] for candidate in candidates.values()]
        field_args = [arg for field_id in fields for arg in ("--field", field_id)]

        blank = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
             "--database", str(database), "--template-sha256", digest, *field_args],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        blank_result = json.loads(blank.stdout)
        validate_contract(schemas["runtime-result"], blank_result)
        assert all(field["value_status"] == "blank" for field in blank_result["fields"])
        assert all(field["evidence"][0]["bbox"] for field in blank_result["fields"])

        output = tmp_path / f"t2201-{language}-filled.pdf"
        filled = subprocess.run(
            [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
             "--database", str(database), "--request", str(request), "--output", str(output)],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        fill_result = json.loads(filled.stdout)
        validate_contract(schemas["runtime-result"], fill_result)
        assert {field["candidate_id"]: field["readback_value"]
                for field in fill_result["written"]} == values
        readback = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
             "--database", str(database), "--template-sha256", digest, *field_args],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        read_result = json.loads(readback.stdout)
        validate_contract(schemas["runtime-result"], read_result)
        assert {field["candidate_id"]: field["value"]
                for field in read_result["fields"]} == values
        assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_manifest_free_t2_schedule301_identity_and_amount_fill_readback(
    tmp_path, monkeypatch, language, capsys,
):
    """The CRA-index path selects T2SCH301 and runs generic bilingual XFA I/O."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database, manifests, pdfs, by_language = _harvest_pinned_t2_form_id(
        tmp_path, monkeypatch, capsys, "T2SCH301",
    )
    manifest = manifests[language]
    pdf = pdfs[language]
    digest = manifest["sha256"]
    selected = by_language[language]
    intake_result = selected["intake"]
    assert intake_result["sha256"] == digest
    assert intake_result["xfa_field_count"] == 12
    assert selected["pdf_selection_method"] == "automatic_rank_v2"
    assert selected["landing_page_purpose_candidate"] == manifest["purpose"]
    validate_contract(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-ingest-result.schema.json").read_text()
    ), intake_result)

    # Keep raw generic evidence and reviewed semantic fields for this artifact
    # together in the same SQLite catalog.
    semantic_result = ingest_pdf(pdf, manifest, database)
    assert semantic_result["read_ready"] is True
    assert semantic_result["fill_ready"] is True
    semantic_contract = describe_form(
        database, "T2SCH301", language, manifest["edition"],
    )
    semantic_fields = {
        field["printed_identifier"]: field
        for field in semantic_contract["semantic_fields"]
    }
    assert set(semantic_fields) == {
        "C", "subtotal_amount", "103", "120", "130", "140", "160",
        "business_number", "corporation_name", "tax_year_end",
    }
    assert semantic_contract["artifacts"][0]["read_status"] == "supported"
    assert semantic_contract["artifacts"][0]["fill_status"] == "supported"
    assert semantic_fields["business_number"]["value_type"] == "identifier"
    assert semantic_fields["103"]["value_type"] == "decimal"

    described = subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
         str(database), "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    description = json.loads(described.stdout)
    validate_contract(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-result.schema.json").read_text()
    ), description)
    document = description["documents"][0]
    assert document["identity"]["source_form_id"] == "T2SCH301"
    assert document["identity"]["source_language"] == language
    rules = document["pdf_rule_candidates"]
    assert rules
    assert all(rule["language"] == language
               and rule["review_status"] == "review_required"
               and rule["logic_status"] == "text_only"
               and rule["bbox"] for rule in rules)
    transfer_text = "line 520" if language == "en" else "ligne 520"
    transfer_rule = next(rule for rule in rules if transfer_text in rule["text"].casefold())
    destination = transfer_rule["printed_reference_candidates"][0]
    assert destination["kind_candidate"] == "line"
    assert destination["identifiers"] == ["520"]
    assert destination["role_candidate"] == "destination"
    assert destination["review_status"] == "review_required"
    candidates = {item["source_ref"]: item for item in document["field_candidates"]}
    corporation_name = candidates["form1.Page1.CorpInfo_Sub.NameOfCorp_TextField"]
    business_number = candidates["form1.Page1.CorpInfo_Sub.BusinessNumber"]
    line_103 = candidates["form1.Page1.Calculation_Sub.Line103_Sub.AmountA_Box"]
    assert corporation_name["value_type_candidate"] == "text"
    assert corporation_name["review_status"] == "review_required"
    assert business_number["value_type_candidate"] == "identifier"
    assert business_number["value_type_method"] == "xfa_business_number_format_and_label_v1"
    assert business_number["review_status"] == "review_required"
    assert business_number["localization"]["language"] == language
    assert business_number["widget_candidates"][0]["display_bbox"]
    assert line_103["value_type_candidate"] == "decimal"
    assert line_103["review_status"] == "review_required"
    assert line_103["widget_candidates"][0]["display_bbox"]

    request = json.loads(
        (ROOT / f"specs/examples/t2sch301-generic-fill.{language}.json").read_text()
    )
    values = request["values"]
    assert set(values) == {
        corporation_name["candidate_id"], business_number["candidate_id"],
        line_103["candidate_id"],
    }
    field_args = [arg for candidate_id in values for arg in ("--field", candidate_id)]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    assert {field["candidate_id"]: field["value_type_candidate"]
            for field in blank_result["fields"]} == {
        corporation_name["candidate_id"]: "text",
        business_number["candidate_id"]: "identifier",
        line_103["candidate_id"]: "decimal",
    }

    output = tmp_path / f"t2sch301-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request",
         str(ROOT / f"specs/examples/t2sch301-generic-fill.{language}.json"),
         "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert {field["candidate_id"]: field["readback_value"]
            for field in fill_result["written"]} == values

    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest, *field_args],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    assert {field["candidate_id"]: field["value"] for field in read_result["fields"]} == values
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize(("language", "suffix", "column_phrase", "date_phrase"), [
    ("en", "e", "Column 1. Year acquired, 4 digits.", "Maturity date."),
    ("fr", "f", "Colonne 1. Année d'acquisition. 4 chiffres.", "Date d'échéance."),
])
def test_manifest_free_t1_schedule3_intake_fill_readback(
    tmp_path, monkeypatch, language, suffix, column_phrase, date_phrase,
):
    """A live-intake T1 schedule can fill a generic candidate without a manifest."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    pdf = ROOT / f"data/sources/t1-ontario/5000-s3-fill-25{suffix}.pdf"
    database = tmp_path / f"t1sch3-generic-{language}.sqlite"
    intake = subprocess.run(
        [sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(pdf),
         "--database", str(database), "--form-id", "5000-S3", "--language", language],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    intake_result = json.loads(intake.stdout)
    digest = intake_result["sha256"]
    assert intake_result["intake_status"] == "review_required"
    assert intake_result["detected_language"] == language
    validate_contract(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-ingest-result.schema.json").read_text()
    ), intake_result)

    described = subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
         str(database), "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    description = json.loads(described.stdout)
    validate_contract(json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-result.schema.json").read_text()
    ), description)
    document = description["documents"][0]
    candidate = next(
        field for field in document["field_candidates"]
        if field["value_type_candidate"] == "text"
        and column_phrase in field["localization"]["description_candidate"]
    )
    amount_candidate = next(
        field for field in document["field_candidates"]
        if field["printed_identifier"] == "10699"
        and field["identifier_kind"] == "line"
        and field["value_type_candidate"] == "decimal"
    )
    date_candidate = next(
        field for field in document["field_candidates"]
        if field["value_type_candidate"] == "date"
        and date_phrase in field["localization"]["description_candidate"]
    )
    read_only_percentage = next(
        field for field in document["field_candidates"]
        if field["printed_identifier"] == "23"
        and field["value_type_candidate"] == "percentage"
    )
    line_17905_options = [
        next(field for field in document["field_candidates"]
             if field["source_ref"].endswith(
                 f"Line17905.RadioButtonGroup.Option{option_number}"
             ))
        for option_number in (1, 2)
    ]
    assert candidate["review_status"] == "review_required"
    assert candidate["localization"]["language"] == language
    assert candidate["widget_candidates"]
    assert candidate["widget_candidates"][0]["display_bbox"]
    assert amount_candidate["review_status"] == "review_required"
    assert amount_candidate["pdf_binding_status"] == "unique_widget_path_candidate"
    assert amount_candidate["widget_candidates"][0]["display_bbox"]
    assert date_candidate["review_status"] == "review_required"
    assert date_candidate["pdf_binding_status"] == "unique_widget_path_candidate"
    assert date_candidate["widget_candidates"][0]["display_bbox"]
    assert read_only_percentage["access_candidate"] == "readOnly"

    selected = [candidate["candidate_id"], amount_candidate["candidate_id"],
                date_candidate["candidate_id"],
                line_17905_options[0]["candidate_id"],
                line_17905_options[1]["candidate_id"]]
    blank_command = [
        sys.executable, "-m", "cra_forms", "read-intake-xfa", "--pdf", str(pdf),
        "--database", str(database), "--template-sha256", digest,
    ]
    for candidate_id in selected:
        blank_command.extend(("--field", candidate_id))
    blank = subprocess.run(
        blank_command,
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    validate_contract(runtime_schema, blank_result)
    blank_by_id = {field["candidate_id"]: field for field in blank_result["fields"]}
    assert all(field["value_status"] == "blank" and field["evidence"][0]["bbox"]
               for field in blank_by_id.values())

    percentage_id = read_only_percentage["candidate_id"]
    percentage_read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake-xfa", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest, "--field", percentage_id],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    assert json.loads(percentage_read.stdout)["fields"][0]["value_status"] == "unsupported"
    blocked_request = tmp_path / f"read-only-{language}.json"
    blocked_request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest,
        "values": {percentage_id: "50"},
    }), encoding="utf-8")
    blocked_output = tmp_path / f"T1SCH3-{language}-read-only.pdf"
    rejected = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(blocked_request),
         "--output", str(blocked_output)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert rejected.returncode != 0
    assert not blocked_output.exists()

    invalid_date_request = tmp_path / f"invalid-date-{language}.json"
    invalid_date_request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest,
        "values": {selected[2]: "20250421"},
    }), encoding="utf-8")
    invalid_date_output = tmp_path / f"T1SCH3-{language}-invalid-date.pdf"
    invalid_date = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(invalid_date_request),
         "--output", str(invalid_date_output)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert invalid_date.returncode != 0
    assert "ISO date" in invalid_date.stderr
    assert not invalid_date_output.exists()

    values = {selected[0]: "2024", selected[1]: "1234.56", selected[2]: "2025-04-21",
              selected[3]: "true", selected[4]: "false"}
    request_path = tmp_path / f"fill-{language}.json"
    request_path.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest,
        "values": values,
    }), encoding="utf-8")
    output_pdf = tmp_path / f"T1SCH3-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(request_path),
         "--output", str(output_pdf)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    written_by_id = {field["candidate_id"]: field for field in fill_result["written"]}
    assert {key: field["readback_value"] for key, field in written_by_id.items()} == values

    readback_command = [
        sys.executable, "-m", "cra_forms", "read-intake-xfa", "--pdf", str(output_pdf),
        "--database", str(database), "--template-sha256", digest,
    ]
    for candidate_id in selected:
        readback_command.extend(("--field", candidate_id))
    readback = subprocess.run(
        readback_command,
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    read_result = json.loads(readback.stdout)
    validate_contract(runtime_schema, read_result)
    readback_by_id = {field["candidate_id"]: field for field in read_result["fields"]}
    assert {key: field["value"] for key, field in readback_by_id.items()} == values
    assert {key: field["value_type_candidate"] for key, field in readback_by_id.items()} == {
        selected[0]: "text", selected[1]: "decimal", selected[2]: "date",
        selected[3]: "boolean", selected[4]: "boolean",
    }
    assert all(field["language"] == language and field["evidence"][0]["bbox"]
               for field in readback_by_id.values())
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
