"""Read and fill hash-pinned, direct AcroForm candidates from generic intake."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from contextlib import nullcontext
from io import BytesIO
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Mapping, Sequence

import pypdfium2 as pdfium
from pypdf import PdfReader, PdfWriter, Transformation
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from .db_writes import OCR_LOCK
from .pdf_safety import ensure_unsigned_pdf
from .generic_intake import (
    _PDFIUM_LOCK, _candidate_role, _canonical_xfa_path, _load_field_printed_references,
    _nullable_bbox, _tesseract_page_text, _widget_rows,
    acroform_structure_sha256,
)
from .xfa_runtime import (
    _path_parts, _split_escaped_path, fill_acroform_values, fill_xfa_values,
    read_xfa_values_with_errors,
)
from .pdf_geometry import Rect, read_pdf_geometry
from .static_discovery import (
    EXTRACTOR_VERSION as STATIC_LAYOUT_VERSION,
    static_layout_structure_sha256,
)


def _source_fields(
    database_path: Path | str, template_sha256: str,
    candidate_ids: Sequence[str] | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    if not re.fullmatch(r"[a-f0-9]{64}", template_sha256):
        raise ValueError("template_sha256 must be a lowercase SHA-256 digest")
    with sqlite3.connect(database_path) as db:
        db.row_factory = sqlite3.Row
        document = db.execute(
            "SELECT sha256,page_count,has_xfa,intake_status FROM intake_documents WHERE sha256=?",
            (template_sha256,),
        ).fetchone()
        if document is None:
            raise ValueError("template hash is not present in the generic intake database")
        if document["has_xfa"]:
            raise ValueError("generic AcroForm runtime does not write XFA or hybrid forms")
        query = (
            "SELECT c.candidate_id,c.source_ref,c.value_type_candidate,c.value_type_method,"
            "c.pdf_binding_status,c.review_status,c.printed_identifier,c.identifier_kind,"
            "c.printed_option_identifier,"
            "c.occurrence_candidate,l.language,l.description_candidate,l.fill_instruction_candidate,"
            "l.localization_language_method,"
            "w.control_index,w.binding_status,k.page_index,k.x0,k.y0,k.x1,k.y1,"
            "k.pdf_x0,k.pdf_y0,k.pdf_x1,k.pdf_y1,"
            "k.display_x0,k.display_y0,k.display_x1,k.display_y1,k.field_type,k.max_length "
            "FROM intake_field_candidates c "
            "LEFT JOIN intake_field_localizations l USING(sha256,candidate_id) "
            "LEFT JOIN intake_field_widgets w USING(sha256,candidate_id) "
            "LEFT JOIN intake_controls k USING(sha256,control_index) "
            "WHERE c.sha256=? AND c.source_kind='acroform'"
        )
        params: list[Any] = [template_sha256]
        if candidate_ids is not None:
            if not candidate_ids or any(not isinstance(item, str) or not item for item in candidate_ids):
                raise ValueError("candidate_ids must be a non-empty list of strings")
            if len(set(candidate_ids)) != len(candidate_ids):
                raise ValueError("candidate_ids must not contain duplicates")
            query += " AND c.candidate_id IN (" + ",".join("?" for _ in candidate_ids) + ")"
            params.extend(candidate_ids)
        query += " ORDER BY c.source_index,w.control_index"
        rows = [dict(row) for row in db.execute(query, params)]
        printed_references_by_candidate = _load_field_printed_references(db, template_sha256)
    if candidate_ids is not None:
        found = {row["candidate_id"] for row in rows}
        if found != set(candidate_ids):
            raise ValueError("one or more requested candidates are missing or are not AcroForm fields")
    if not rows:
        raise ValueError("the selected template has no AcroForm field candidates")
    grouped: dict[str, dict[str, Any]] = {}
    for row in rows:
        item = grouped.setdefault(row["candidate_id"], {
            "candidate_id": row["candidate_id"], "source_ref": row["source_ref"],
            "value_type": row["value_type_candidate"], "value_type_method": row["value_type_method"],
            "description": row["description_candidate"], "language": row["language"],
            "printed_identifier": row["printed_identifier"],
            "printed_option_identifier": row["printed_option_identifier"],
            "identifier_kind": row["identifier_kind"],
            "occurrence": row["occurrence_candidate"],
            "fill_instruction": row["fill_instruction_candidate"],
            "localization_language_method": row["localization_language_method"],
            "candidate_role": "acroform_widget_candidate",
            "candidate_role_method": "acroform_widget_presence_v1",
            "review_status": row["review_status"], "pdf_binding_status": row["pdf_binding_status"],
            "printed_reference_candidates": printed_references_by_candidate.get(
                row["candidate_id"], [],
            ),
            "widgets": [],
        })
        if row["control_index"] is not None:
            item["widgets"].append({
                "control_index": row["control_index"], "binding_status": row["binding_status"],
                "page_index": row["page_index"], "bbox": [row["x0"], row["y0"], row["x1"], row["y1"]],
                "coordinate_space": "pymupdf_page_top_left_points",
                "pdf_user_bbox": _nullable_bbox([row["pdf_x0"], row["pdf_y0"],
                                                  row["pdf_x1"], row["pdf_y1"]]),
                "pdf_user_bbox_coordinate_space": (
                    "pdf_user_space_bottom_left_points" if row["pdf_x0"] is not None else None
                ),
                "display_bbox": _nullable_bbox([row["display_x0"], row["display_y0"],
                                                row["display_x1"], row["display_y1"]]),
                "display_bbox_coordinate_space": (
                    "crop_relative_top_left_rotated_pdf_points"
                    if row["display_x0"] is not None else None
                ),
                "field_type": row["field_type"],
                "max_length": row["max_length"],
            })
    fields = list(grouped.values())
    if candidate_ids is not None:
        fields.sort(key=lambda field: candidate_ids.index(field["candidate_id"]))
    return dict(document), fields


def _pdf_fields(pdf_path: Path | str, *, allow_xfa: bool = False
                ) -> tuple[str, PdfReader, dict[str, Any]]:
    path = Path(pdf_path)
    data = path.read_bytes()
    if not data.startswith(b"%PDF-"):
        raise ValueError("input must be a valid PDF")
    reader = PdfReader(path, strict=True)
    if reader.is_encrypted and not reader.decrypt(""):
        raise ValueError("encrypted PDF cannot be opened with the empty password")
    root = reader.trailer["/Root"].get_object()
    acro = root.get("/AcroForm")
    acro = acro.get_object() if hasattr(acro, "get_object") else acro
    if acro and acro.get("/XFA") and not allow_xfa:
        raise ValueError("generic AcroForm runtime does not read or write XFA or hybrid forms")
    return hashlib.sha256(data).hexdigest(), reader, reader.get_fields() or {}


def _expected_text_field(fields: Mapping[str, Any], field: dict[str, Any]) -> Any:
    name = field["source_ref"]
    native = fields.get(name)
    if native is None:
        raise ValueError(f"PDF field {name!r} is missing from the input document")
    if str(native.get("/FT")) != "/Tx":
        raise ValueError(f"PDF field {name!r} is not a native text field")
    if not field["widgets"]:
        raise ValueError(f"candidate {field['candidate_id']!r} has no linked widget geometry")
    return native


def _checkbox_state_mapping(pdf_path: Path | str, field: dict[str, Any],
                            native_fields: Mapping[str, Any] | None = None
                            ) -> tuple[str, str] | None:
    """Return raw on/off exports only for one native checkbox with declared appearances."""
    if (field.get("value_type") != "boolean" or len(field.get("widgets", [])) != 1
            or str(field["widgets"][0].get("field_type", "")).casefold() != "checkbox"):
        return None
    if native_fields is None:
        _, _, native_fields = _pdf_fields(pdf_path)
    native = native_fields.get(field["source_ref"])
    if native is None or str(native.get("/FT")) != "/Btn":
        return None
    field_object = native.indirect_reference.get_object()
    annotations = field_object.get("/Kids") or [native.indirect_reference]
    if len(annotations) != 1:
        return None
    annotation = annotations[0].get_object()
    appearance = annotation.get("/AP")
    appearance = appearance.get_object() if hasattr(appearance, "get_object") else appearance
    normal = appearance.get("/N") if appearance else None
    normal = normal.get_object() if hasattr(normal, "get_object") else normal
    if normal is None:
        return None
    states = [str(state) for state in normal.keys()]
    on_states = [state for state in states if state != "/Off"]
    declared = {str(state) for state in (native.get("/_States_") or [])}
    if (len(on_states) != 1 or "/Off" not in states
            or on_states[0] not in declared or "/Off" not in declared):
        return None
    return on_states[0], "/Off"


def _acroform_choice_options(field: dict[str, Any],
                             native_fields: Mapping[str, Any]) -> list[dict[str, str]] | None:
    """Extract only finite, non-editable, single-select AcroForm choices."""
    if (field.get("value_type") != "enum" or len(field.get("widgets", [])) != 1
            or str(field["widgets"][0].get("field_type", "")).casefold()
            not in {"combobox", "listbox"}):
        return None
    native = native_fields.get(field["source_ref"])
    if native is None or str(native.get("/FT")) != "/Ch":
        return None
    flags = int(native.get("/Ff", 0))
    editable_combo = bool(flags & (1 << 18))
    multi_select = bool(flags & (1 << 21))
    raw_options = native.get("/Opt")
    if editable_combo or multi_select or not raw_options:
        return None
    options: list[dict[str, str]] = []
    for option in raw_options:
        option = option.get_object() if hasattr(option, "get_object") else option
        if isinstance(option, (list, tuple)):
            if len(option) != 2:
                return None
            export, label = option
            export = export.get_object() if hasattr(export, "get_object") else export
            label = label.get_object() if hasattr(label, "get_object") else label
            options.append({"value": str(export), "label": str(label)})
        else:
            value = str(option)
            options.append({"value": value, "label": value})
    values = [option["value"] for option in options]
    if any(not value for value in values) or len(set(values)) != len(values):
        return None
    return options


def _acroform_radio_options(pdf_path: Path | str, field: dict[str, Any],
                            native_fields: Mapping[str, Any]
                            ) -> tuple[list[str], list[dict[str, str]]] | None:
    """Map ordered AcroForm radio kids to their own distinct declared appearance states."""
    if (field.get("value_type") != "enum" or len(field.get("widgets", [])) < 2
            or any(str(widget.get("field_type", "")).casefold() != "radiobutton"
                   for widget in field["widgets"])):
        return None
    native = native_fields.get(field["source_ref"])
    if native is None or str(native.get("/FT")) != "/Btn":
        return None
    flags = int(native.get("/Ff", 0))
    if not flags & (1 << 15) or flags & (1 << 16):
        return None
    field_object = native.indirect_reference.get_object()
    kids = field_object.get("/Kids") or []
    raw_options = native.get("/Opt")
    if len(kids) != len(field["widgets"]) or len(kids) < 2 or not raw_options or len(raw_options) != len(kids):
        return None

    # AcroForm /Opt entries are ordered with /Kids. Confirm that this PDF's
    # annotation order agrees with the intake widget order before pairing them.
    observed = [
        (int(widget["page_index"]), int(widget["xref"]))
        for widget in _read_native_widgets(pdf_path, native_fields)
        if str(widget["field_name"]) == field["source_ref"]
    ]
    kid_ids = [reference.idnum for reference in kids]
    if (len(observed) != len(kids)
            or [xref for _, xref in observed] != kid_ids
            or [page for page, _ in observed] != [int(widget["page_index"]) for widget in field["widgets"]]):
        return None

    on_states: list[str] = []
    for reference in kids:
        kid = reference.get_object()
        appearance = kid.get("/AP")
        appearance = appearance.get_object() if hasattr(appearance, "get_object") else appearance
        normal = appearance.get("/N") if appearance else None
        normal = normal.get_object() if hasattr(normal, "get_object") else normal
        if normal is None:
            return None
        states = [str(state) for state in normal.keys()]
        on = [state for state in states if state != "/Off"]
        if "/Off" not in states or len(on) != 1:
            return None
        on_states.append(on[0])
    declared = {str(state) for state in (native.get("/_States_") or [])}
    if len(set(on_states)) != len(on_states) or not set(on_states).issubset(declared):
        return None

    options: list[dict[str, str]] = []
    for state, option in zip(on_states, raw_options, strict=True):
        option = option.get_object() if hasattr(option, "get_object") else option
        if isinstance(option, (list, tuple)):
            if len(option) != 2:
                return None
            export, label = option
            export = export.get_object() if hasattr(export, "get_object") else export
            label = label.get_object() if hasattr(label, "get_object") else label
            options.append({"value": state, "label": str(label), "pdf_option_export": str(export)})
        else:
            value = str(option)
            options.append({"value": state, "label": value, "pdf_option_export": value})
    exports = [option["pdf_option_export"] for option in options]
    if any(not value for value in exports) or len(set(exports)) != len(exports):
        return None
    return on_states, options


def _validate_widget_geometry(pdf_path: Path | str, fields: Sequence[dict[str, Any]]) -> None:
    observed: dict[str, list[tuple[int, tuple[float, float, float, float]]]] = {}
    for widget in _read_native_widgets(pdf_path):
        observed.setdefault(str(widget["field_name"]), []).append(
            (int(widget["page_index"]), tuple(float(value) for value in widget["bbox"]))
        )
    for field in fields:
        actual = observed.get(field["source_ref"], [])
        expected = field["widgets"]
        if len(actual) != len(expected):
            raise ValueError(f"PDF field {field['source_ref']!r} widget count differs from the hash-pinned template")
        for widget in expected:
            target = tuple(widget["bbox"])
            if not any(page_index == widget["page_index"] and
                       all(abs(actual_value - target_value) <= 0.5
                           for actual_value, target_value in zip(bbox, target, strict=True))
                       for page_index, bbox in actual):
                raise ValueError(f"PDF field {field['source_ref']!r} geometry differs from the hash-pinned template")


def _read_native_widgets(
    pdf_path: Path | str, native_fields: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Read ordered widget annotations and their visible-page geometry with pypdf."""
    reader = PdfReader(pdf_path, strict=True)
    fields = native_fields if native_fields is not None else (reader.get_fields() or {})
    return [
        widget
        for page_index, page in enumerate(reader.pages)
        for widget in _widget_rows(page, page_index, fields)
    ]


def read_intake_fields(
    pdf_path: Path | str, database_path: Path | str, template_sha256: str,
    candidate_ids: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Read direct text-widget values using candidate IDs from a pinned blank template."""
    document, intake_fields = _source_fields(database_path, template_sha256, candidate_ids)
    input_sha256, reader, native_fields = _pdf_fields(pdf_path)
    if len(reader.pages) != document["page_count"]:
        raise ValueError("input page count differs from the hash-pinned template")
    _validate_widget_geometry(pdf_path, intake_fields)
    fields = []
    issues = []
    for item in intake_fields:
        state_options = []
        checkbox_states = _checkbox_state_mapping(pdf_path, item, native_fields)
        choice_options = _acroform_choice_options(item, native_fields)
        radio_data = _acroform_radio_options(pdf_path, item, native_fields)
        if radio_data is not None:
            on_states, radio_options = radio_data
            native = native_fields[item["source_ref"]]
            raw_value = native.get("/V")
            value = None if raw_value is None else str(raw_value)
            native_object = native.indirect_reference.get_object()
            kids = native_object.get("/Kids") or []
            appearances = [str(kid.get_object().get("/AS", "/Off")) for kid in kids]
            if value in {None, "/Off"}:
                expected_appearances = ["/Off"] * len(kids)
            elif value in on_states:
                selected = on_states.index(value)
                expected_appearances = [state if index == selected else "/Off"
                                        for index, state in enumerate(on_states)]
            else:
                expected_appearances = []
            if not expected_appearances or appearances != expected_appearances:
                value_status = "unsupported"
                issues.append({"candidate_id": item["candidate_id"], "code": "RADIO_APPEARANCE_STATE_MISMATCH",
                               "message": "native radio /V and ordered widget /AS states are inconsistent"})
            else:
                value_status = "blank" if value is None else "present"
            value = None if value is None else value
            state_options = [{"value": "/Off", "label": None, "pdf_option_export": None,
                              "mapping_status": "raw_pdf_off_state",
                              "extraction_method": "acroform-radio-kids-v1"},
                             *[{**option, "mapping_status": "ordered_pdf_radio_option",
                                "extraction_method": "acroform-radio-kids-v1"}
                               for option in radio_options]]
        elif choice_options is not None:
            native = native_fields[item["source_ref"]]
            raw_value = native.get("/V")
            value = None if raw_value is None else str(raw_value)
            allowed = {option["value"] for option in choice_options}
            if value is not None and value not in allowed:
                value_status = "unsupported"
                issues.append({"candidate_id": item["candidate_id"], "code": "UNKNOWN_CHOICE_VALUE",
                               "message": "native choice value is not one of its declared export values"})
            else:
                value_status = "blank" if value is None else "present"
            state_options = [{**option, "mapping_status": "raw_pdf_choice_option",
                              "extraction_method": "acroform-opt-array-v1"}
                             for option in choice_options]
        elif checkbox_states is not None:
            native = native_fields[item["source_ref"]]
            raw_value = native.get("/V")
            value = None if raw_value is None else str(raw_value)
            allowed = set(checkbox_states)
            native_object = native.indirect_reference.get_object()
            widget_references = native_object.get("/Kids") or [native.indirect_reference]
            widget_object = widget_references[0].get_object()
            appearance_value = widget_object.get("/AS")
            appearance_value = None if appearance_value is None else str(appearance_value)
            if value is not None and value not in allowed:
                value_status = "unsupported"
                issues.append({"candidate_id": item["candidate_id"], "code": "UNKNOWN_BUTTON_STATE",
                               "message": "native checkbox value is not a declared on/off export"})
            elif value is not None and appearance_value != value:
                value_status = "unsupported"
                issues.append({"candidate_id": item["candidate_id"], "code": "BUTTON_APPEARANCE_STATE_MISMATCH",
                               "message": "native checkbox /AS does not match its /V export"})
            else:
                value_status = "blank" if value is None else "present"
            state_options = [{"value": state, "label": None, "mapping_status": "raw_pdf_appearance_state",
                             "extraction_method": "acroform-widget-appearance-v1"}
                            for state in checkbox_states]
        else:
            try:
                native = _expected_text_field(native_fields, item)
            except ValueError as exc:
                value = None
                value_status = "unsupported"
                issues.append({"candidate_id": item["candidate_id"], "code": "UNSUPPORTED_NATIVE_CONTROL",
                               "message": str(exc)})
            else:
                raw_value = native.get("/V")
                value = None if raw_value is None else str(raw_value)
                value_status = "blank" if value in (None, "") else "present"
        fields.append({
            "candidate_id": item["candidate_id"], "source_ref": item["source_ref"],
            "value_type_candidate": item["value_type"], "value_type_method": item["value_type_method"],
            "description_candidate": item["description"], "language": item["language"],
            "localization_language_method": item["localization_language_method"],
            "candidate_role": item["candidate_role"],
            "candidate_role_method": item["candidate_role_method"],
            "printed_identifier_candidate": item["printed_identifier"],
            "printed_reference_candidates": item["printed_reference_candidates"],
            "printed_option_identifier_candidate": item["printed_option_identifier"],
            "identifier_kind_candidate": item["identifier_kind"],
            "occurrence_candidate": item["occurrence"],
            "fill_instruction_candidate": item["fill_instruction"],
            "value": value, "value_status": value_status,
            "state_options": state_options,
            "evidence": item["widgets"], "mapping_review_status": item["review_status"],
        })
    return {
        "contract_version": "1", "operation": "read_intake_fields",
        "status": "partial" if issues else "complete",
        "document": {"template_sha256": template_sha256, "input_sha256": input_sha256,
                     "page_count": len(reader.pages), "language": fields[0]["language"] if fields else None},
        "fields": fields, "semantic_mapping_status": "review_required",
        "tax_validation_status": "not_implemented", "issues": issues,
    }


def _validate_value(field: dict[str, Any], value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field['candidate_id']}: values must be strings")
    value_type = field["value_type"]
    if value_type in {"unknown", "boolean", "enum"}:
        raise ValueError(f"{field['candidate_id']}: unsupported candidate value type {value_type!r}")
    if value_type in {"decimal", "percentage"}:
        if not re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)", value):
            raise ValueError(f"{field['candidate_id']}: expected a plain decimal string")
        try:
            number = Decimal(value)
        except InvalidOperation as exc:
            raise ValueError(f"{field['candidate_id']}: invalid decimal value") from exc
        if not number.is_finite():
            raise ValueError(f"{field['candidate_id']}: decimal must be finite")
    elif value_type == "integer" and not re.fullmatch(r"[+-]?\d+", value):
        raise ValueError(f"{field['candidate_id']}: expected an integer string")
    elif value_type == "date":
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise ValueError(f"{field['candidate_id']}: expected an ISO date (YYYY-MM-DD)")
        try:
            date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError(f"{field['candidate_id']}: expected an ISO date (YYYY-MM-DD)") from exc
    return value


def _validate_max_length(candidate_id: str, value: str, max_length: int | None) -> str:
    if max_length is not None and len(value) > int(max_length):
        raise ValueError(
            f"{candidate_id}: value exceeds PDF maximum length of {int(max_length)} characters"
        )
    return value


def _normalize_xfa_date_value(field: Mapping[str, Any], value: str) -> str:
    """Expose date-like XFA storage as ISO text while retaining its source mask."""
    if field.get("format_picture") == "text{99999999}" and re.fullmatch(r"\d{8}", value):
        value = f"{value[:4]}-{value[4:6]}-{value[6:8]}"
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError as exc:
        raise ValueError(f"{field['candidate_id']}: invalid date value in XFA dataset") from exc


def _xfa_date_storage_value(field: Mapping[str, Any], value: str) -> str:
    """Encode an ISO date to the compact storage mask used by some CRA fields."""
    if field.get("format_picture") == "text{99999999}":
        return date.fromisoformat(value).strftime("%Y%m%d")
    return value


def fill_intake_fields(
    pdf_path: Path | str, database_path: Path | str, template_sha256: str,
    values: Mapping[str, Any], output_path: Path | str,
) -> dict[str, Any]:
    """Fill explicitly selected direct AcroForm text fields and require exact readback."""
    if not isinstance(values, Mapping) or not values:
        raise ValueError("values must be a non-empty object keyed by intake candidate ID")
    candidate_ids = list(values)
    _, intake_fields = _source_fields(database_path, template_sha256, candidate_ids)
    source_path = Path(pdf_path)
    signature_policy, signature_evidence = ensure_unsigned_pdf(source_path)
    output = Path(output_path)
    if source_path.resolve() == output.resolve():
        raise ValueError("output PDF must not overwrite the input")
    if output.exists():
        raise ValueError("output PDF already exists; choose a new path")
    input_sha256, _, native_fields = _pdf_fields(source_path)
    if input_sha256 != template_sha256:
        raise ValueError("fill input must match the exact hash-pinned blank template")
    field_by_id = {item["candidate_id"]: item for item in intake_fields}
    _validate_widget_geometry(source_path, intake_fields)
    native_values: dict[str, str] = {}
    button_states: dict[str, str] = {}
    radio_groups: dict[str, dict[str, Any]] = {}
    for candidate_id, value in values.items():
        field = field_by_id[candidate_id]
        if field["pdf_binding_status"] != "widget_field_candidate":
            raise ValueError(f"{candidate_id}: PDF field binding is not a direct native candidate")
        native_field = native_fields.get(field["source_ref"])
        if native_field is None:
            raise ValueError(f"PDF field {field['source_ref']!r} is missing from the input document")
        if int(native_field.get("/Ff", 0)) & 1:
            raise ValueError(f"{candidate_id}: PDF field is read-only")
        checkbox_states = _checkbox_state_mapping(source_path, field, native_fields)
        choice_options = _acroform_choice_options(field, native_fields)
        radio_data = _acroform_radio_options(source_path, field, native_fields)
        if radio_data is not None:
            on_states, _ = radio_data
            if not isinstance(value, str) or value not in {"/Off", *on_states}:
                raise ValueError(f"{candidate_id}: value must match one of the extracted raw radio states")
            native_values[field["source_ref"]] = value
            if value == "/Off":
                button_states[field["source_ref"]] = "/Off"
            else:
                radio_groups[field["source_ref"]] = {
                    "widget_on_states": on_states, "selected_index": on_states.index(value),
                }
        elif choice_options is not None:
            allowed = {option["value"] for option in choice_options}
            if not isinstance(value, str) or value not in allowed:
                raise ValueError(f"{candidate_id}: value must match one of the extracted raw choice options")
            native_values[field["source_ref"]] = value
        elif checkbox_states is not None:
            if not isinstance(value, str) or value not in checkbox_states:
                raise ValueError(f"{candidate_id}: value must match one of the extracted raw checkbox states")
            native_values[field["source_ref"]] = value
            button_states[field["source_ref"]] = value
        else:
            _expected_text_field(native_fields, field)
            normalized_value = _validate_value(field, value)
            maximum_lengths = [
                int(widget["max_length"]) for widget in field["widgets"]
                if widget.get("max_length") is not None
            ]
            max_length = min(maximum_lengths) if maximum_lengths else None
            native_values[field["source_ref"]] = _validate_max_length(
                candidate_id, normalized_value, max_length,
            )
    fill_acroform_values(source_path, output, native_values, radio_groups=radio_groups,
                         button_states=button_states)
    try:
        readback = read_intake_fields(output, database_path, template_sha256, candidate_ids)
        observed = {field["candidate_id"]: field["value"] for field in readback["fields"]}
        mismatches = [candidate_id for candidate_id, value in values.items()
                      if observed.get(candidate_id) != value]
        if mismatches:
            raise ValueError("written AcroForm values did not read back exactly: " + ", ".join(mismatches))
    except Exception:
        output.unlink(missing_ok=True)
        raise
    return {
        "contract_version": "1", "operation": "fill_intake_fields", "status": "complete",
        "document": {"template_sha256": template_sha256, "input_sha256": input_sha256,
                     "output_sha256": readback["document"]["input_sha256"], "output_path": str(output),
                     "signature_policy": signature_policy,
                     "signature_evidence": signature_evidence},
        "written": [{"candidate_id": candidate_id, "source_ref": field_by_id[candidate_id]["source_ref"],
                     "printed_identifier_candidate": field_by_id[candidate_id]["printed_identifier"],
                     "printed_reference_candidates": field_by_id[candidate_id]["printed_reference_candidates"],
                     "printed_option_identifier_candidate": field_by_id[candidate_id]["printed_option_identifier"],
                     "identifier_kind_candidate": field_by_id[candidate_id]["identifier_kind"],
                     "occurrence_candidate": field_by_id[candidate_id]["occurrence"],
                     "description_candidate": field_by_id[candidate_id]["description"],
                     "localization_language_method": field_by_id[candidate_id]["localization_language_method"],
                     "candidate_role": field_by_id[candidate_id]["candidate_role"],
                     "candidate_role_method": field_by_id[candidate_id]["candidate_role_method"],
                     "fill_instruction_candidate": field_by_id[candidate_id]["fill_instruction"],
                     "value": values[candidate_id], "readback_value": observed[candidate_id],
                     "evidence": field_by_id[candidate_id]["widgets"],
                     "mapping_review_status": field_by_id[candidate_id]["review_status"]}
                    for candidate_id in candidate_ids],
        "semantic_mapping_status": "review_required", "tax_validation_status": "not_implemented",
        "appearance_status": "not_independently_verified", "issues": [],
    }


def _source_cells(database_path: Path | str, template_sha256: str,
                  candidate_ids: Sequence[str] | None = None) -> tuple[int, str, list[dict[str, Any]]]:
    """Load hash-pinned blank vector cells without promoting heuristic meaning."""
    if not re.fullmatch(r"[a-f0-9]{64}", template_sha256):
        raise ValueError("template_sha256 must be a lowercase SHA-256 digest")
    with sqlite3.connect(database_path) as db:
        db.row_factory = sqlite3.Row
        run = db.execute(
            "SELECT extractor_version,page_count FROM static_layout_runs "
            "WHERE source_sha256=? AND extractor_version=?",
            (template_sha256, STATIC_LAYOUT_VERSION),
        ).fetchone()
        if run is None:
            raise ValueError("template hash has no current static-layout candidates in the intake database")
        query = ("SELECT page_index,candidate_id,x0,y0,x1,y1,coordinate_space,label_text_candidate,"
                 "value_type_guess,review_status,writable,candidate_json FROM static_layout_candidates "
                 "WHERE source_sha256=? AND extractor_version=?")
        params: list[Any] = [template_sha256, run["extractor_version"]]
        if candidate_ids is not None:
            if not candidate_ids or any(not isinstance(item, str) or not item for item in candidate_ids):
                raise ValueError("candidate_ids must be a non-empty list of strings")
            if len(set(candidate_ids)) != len(candidate_ids):
                raise ValueError("candidate_ids must not contain duplicates")
            query += " AND candidate_id IN (" + ",".join("?" for _ in candidate_ids) + ")"
            params.extend(candidate_ids)
        query += " ORDER BY page_index,candidate_id"
        cells = [dict(row) for row in db.execute(query, params)]
    if candidate_ids is not None and {cell["candidate_id"] for cell in cells} != set(candidate_ids):
        raise ValueError("one or more requested candidates are missing from the pinned layout")
    if not cells:
        raise ValueError("the selected template has no static-layout cell candidates")
    for cell in cells:
        if cell["review_status"] != "review_required" or cell["writable"]:
            raise ValueError("static candidates must remain review-required and non-writable")
        cell["bbox"] = [cell.pop(key) for key in ("x0", "y0", "x1", "y1")]
    if candidate_ids is not None:
        cells.sort(key=lambda cell: candidate_ids.index(cell["candidate_id"]))
    return int(run["page_count"]), str(run["extractor_version"]), cells


def fill_intake_cells(pdf_path: Path | str, database_path: Path | str, template_sha256: str,
                      values: Mapping[str, Any], output_path: Path | str) -> dict[str, Any]:
    """Overlay supplied strings in discovered blank cells, then require exact text readback."""
    if not isinstance(values, Mapping) or not values:
        raise ValueError("values must be a non-empty object keyed by static candidate ID")
    page_count, version, cells = _source_cells(database_path, template_sha256, list(values))
    source, output = Path(pdf_path), Path(output_path)
    signature_policy, signature_evidence = ensure_unsigned_pdf(source)
    if source.resolve() == output.resolve():
        raise ValueError("output PDF must not overwrite the input")
    if output.exists():
        raise ValueError("output PDF already exists; choose a new path")
    data = source.read_bytes()
    input_sha = hashlib.sha256(data).hexdigest()
    if input_sha != template_sha256:
        raise ValueError("fill input must match the exact hash-pinned blank template")
    prepared = [(cell, _validate_value(
        {"candidate_id": cell["candidate_id"], "value_type": cell["value_type_guess"]},
        values[cell["candidate_id"]],
    )) for cell in cells]
    reader = PdfReader(BytesIO(data), strict=True)
    try:
        if len(reader.pages) != page_count:
            raise ValueError("input page count differs from the hash-pinned template")
        if _read_native_widgets(source):
            raise ValueError("static-cell overlay runtime does not accept AcroForm or hybrid PDFs")
        page_sizes: list[tuple[float, float]] = []
        page_transforms: list[Transformation] = []
        page_text_offsets: list[tuple[float, float]] = []
        for page_index, page in enumerate(reader.pages):
            crop = page.cropbox
            crop_x0, crop_y0 = float(crop.left), float(crop.bottom)
            crop_x1, crop_y1 = float(crop.right), float(crop.top)
            crop_width, crop_height = crop_x1 - crop_x0, crop_y1 - crop_y0
            rotation = int(page.get("/Rotate", 0) or 0) % 360
            if crop_width <= 0 or crop_height <= 0 or rotation != 0:
                raise ValueError(
                    "static-cell overlay requires unrotated pages with positive crop geometry"
                )
            page_sizes.append((crop_width, crop_height))
            page_text_offsets.append((crop_x0, float(page.mediabox.top) - crop_y1))
            # Overlay pages are authored in visible display coordinates with
            # a bottom-left origin. Map that space back into PDF user space;
            # the original /Rotate and /CropBox then display it with the form.
            page_transforms.append(Transformation((1, 0, 0, 1, crop_x0, crop_y0)))
        cells_by_page: dict[int, list[tuple[dict[str, Any], str]]] = {}
        for cell, value in prepared:
            page_index = int(cell["page_index"])
            if not 0 <= page_index < len(reader.pages):
                raise ValueError("static candidate page is outside the hash-pinned document")
            x0, y0, x1, y1 = (float(value) for value in cell["bbox"])
            page_width, page_height = page_sizes[page_index]
            if (x1 <= x0 or y1 <= y0 or x0 < 0 or y0 < 0
                    or x1 > page_width or y1 > page_height):
                raise ValueError("static candidate geometry is outside the hash-pinned page")
            inset_x0, inset_x1 = x0 + 1.5, x1 - 1.5
            inset_top, inset_bottom = y0 + 1, y1 - 1
            inset_height = inset_bottom - inset_top
            if inset_x1 <= inset_x0 or inset_height <= 0:
                raise ValueError("static candidate is too small for text placement")
            font_size = min(9.0, max(3.0, inset_height * 0.45))
            if stringWidth(value, "Helvetica", font_size) > inset_x1 - inset_x0:
                raise ValueError(f"{cell['candidate_id']}: value does not fit inside the candidate cell")
            cells_by_page.setdefault(page_index, []).append((cell, value))
        overlay_bytes = BytesIO()
        output_canvas = canvas.Canvas(overlay_bytes, pageCompression=1)
        for page_index, (page_width, page_height) in enumerate(page_sizes):
            output_canvas.setPageSize((page_width, page_height))
            for cell, value in cells_by_page.get(page_index, []):
                x0, y0, x1, y1 = (float(number) for number in cell["bbox"])
                inset_x0, inset_x1 = x0 + 1.5, x1 - 1.5
                inset_top, inset_bottom = y0 + 1, y1 - 1
                font_size = min(9.0, max(3.0, (inset_bottom - inset_top) * 0.45))
                baseline = page_height - (inset_top + inset_bottom) / 2 - font_size * 0.2555
                output_canvas.setFont("Helvetica", font_size)
                output_canvas.setFillColorRGB(0, 0, 0)
                output_canvas.drawString(inset_x0, baseline, value)
            output_canvas.showPage()
        output_canvas.save()
        overlay_reader = PdfReader(BytesIO(overlay_bytes.getvalue()), strict=True)
        writer = PdfWriter()
        writer.clone_document_from_reader(reader)
        for page_index, overlay_page in enumerate(overlay_reader.pages):
            writer.pages[page_index].merge_transformed_page(
                overlay_page, page_transforms[page_index], over=True,
            )
        with output.open("wb") as output_stream:
            writer.write(output_stream)
    except Exception:
        output.unlink(missing_ok=True)
        raise
    try:
        selected_pages = sorted({int(cell["page_index"]) for cell, _ in prepared})
        filled_pages = read_pdf_geometry(
            output.read_bytes(), page_indices=selected_pages,
        )
        filled_by_index = {page.page_index: page for page in filled_pages}
        written = []
        for cell, value in prepared:
            page_index = int(cell["page_index"])
            page = filled_by_index[page_index]
            bbox = tuple(float(number) for number in cell["bbox"])
            offset_x, offset_y = page_text_offsets[page_index]
            page_bbox = Rect(bbox[0] + offset_x, bbox[1] + offset_y,
                             bbox[2] + offset_x, bbox[3] + offset_y)
            observed = " ".join(page.text_in_rect(page_bbox).split())
            if observed != value:
                raise ValueError(f"{cell['candidate_id']}: static text failed exact PDF readback")
            x0, y0, x1, y1 = bbox
            visible_glyphs = [glyph for glyph in page.of_kind("glyph")
                              if x0 <= glyph.bbox.left + (glyph.bbox.width / 2) - offset_x <= x1
                              and y0 <= glyph.bbox.top + (glyph.bbox.height / 2) - offset_y <= y1
                              and str(glyph.text or "").strip()]
            if (not visible_glyphs or any(
                glyph.bbox.left - offset_x < x0 - 0.1
                or glyph.bbox.right - offset_x > x1 + 0.1
                or glyph.bbox.top - offset_y < y0 - 0.1
                or glyph.bbox.bottom - offset_y > y1 + 0.1
                for glyph in visible_glyphs
            )):
                raise ValueError(f"{cell['candidate_id']}: overlay glyphs exceed the candidate cell")
            written.append({"candidate_id": cell["candidate_id"], "value": value,
                            "readback_value": observed,
                            "evidence": [{"page_index": cell["page_index"], "bbox": cell["bbox"],
                                          "coordinate_space": cell["coordinate_space"],
                                          "label_candidate": cell["label_text_candidate"]}],
                            "mapping_review_status": "review_required"})
    except Exception:
        output.unlink(missing_ok=True)
        raise
    return {"contract_version": "1", "operation": "fill_intake_cells", "status": "complete",
            "document": {"template_sha256": template_sha256, "input_sha256": input_sha,
                         "output_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
                         "output_path": str(output), "page_count": page_count,
                         "extractor_version": version,
                         "signature_policy": signature_policy,
                         "signature_evidence": signature_evidence}, "written": written,
            "semantic_mapping_status": "review_required", "tax_validation_status": "not_implemented",
            "appearance_status": "text_readback_only", "issues": []}


def _ocr_page_words(
    pdf_path: Path | str, page_index: int, language: str, *, dpi: int = 300,
) -> tuple[str, list[dict[str, Any]]]:
    """OCR one page through PDFium and return positioned Tesseract TSV words."""
    with _PDFIUM_LOCK:
        document = pdfium.PdfDocument(Path(pdf_path).read_bytes())
        try:
            page = document[int(page_index)]
            with OCR_LOCK:
                return _tesseract_page_text(page, dpi=dpi, language=language)
        finally:
            document.close()


def read_intake_cells(
    pdf_path: Path | str, database_path: Path | str, template_sha256: str,
    candidate_ids: Sequence[str] | None = None, *, ocr: bool = False,
    ocr_language: str = "eng+fra",
) -> dict[str, Any]:
    """Read candidate cell text, optionally OCRing only pages that contain requested cells."""
    if not isinstance(ocr, bool):
        raise ValueError("ocr must be a boolean")
    if ocr_language not in {"eng", "fra", "eng+fra"}:
        raise ValueError("ocr_language must be eng, fra, or eng+fra")
    expected_pages, version, cells = _source_cells(database_path, template_sha256, candidate_ids)
    path = Path(pdf_path)
    input_sha = hashlib.sha256(path.read_bytes()).hexdigest()
    with sqlite3.connect(database_path) as db:
        db.row_factory = sqlite3.Row
        source_spans = db.execute(
            "SELECT page_index,text FROM intake_text_spans WHERE sha256=? ORDER BY page_index,span_index",
            (template_sha256,),
        ).fetchall()
        source_sizes = db.execute(
            "SELECT page_index,width,height FROM intake_pages WHERE sha256=? ORDER BY page_index",
            (template_sha256,),
        ).fetchall()
    anchors: dict[int, list[str]] = {}
    for row in source_spans:
        normalized = re.sub(r"\s+", "", str(row["text"])).casefold()
        if len(normalized) >= 4 and sum(character.isalpha() for character in normalized) >= 3:
            anchors.setdefault(int(row["page_index"]), []).append(normalized)
    try:
        document_context = nullcontext(read_pdf_geometry(path.read_bytes()))
    except Exception as exc:
        raise ValueError(f"could not open input PDF: {exc}") from exc
    ocr_cache: dict[int, tuple[str, list[dict[str, Any]]] | None] = {}
    issues: list[dict[str, Any]] = []

    def get_ocr_words(page_index: int) -> tuple[str, list[dict[str, Any]]] | None:
        if page_index not in ocr_cache:
            try:
                ocr_cache[page_index] = _ocr_page_words(path, page_index, ocr_language)
            except Exception as exc:
                ocr_cache[page_index] = None
                issues.append({
                    "code": "ocr_unavailable", "page_index": page_index,
                    "message": f"{type(exc).__name__}: {exc}",
                })
        return ocr_cache[page_index]

    try:
        with document_context as document:
            if len(document) != expected_pages:
                raise ValueError("input page count differs from the hash-pinned template")
            if len(source_sizes) != expected_pages:
                raise ValueError("template page geometry is missing from generic intake")
            for page_index, (page, size) in enumerate(zip(document, source_sizes, strict=True)):
                if abs(float(page.width) - size["width"]) > 1 or abs(float(page.height) - size["height"]) > 1:
                    raise ValueError("input page geometry differs from the hash-pinned template")
                page_text = re.sub(r"\s+", "", page.text).casefold()
                if input_sha != template_sha256:
                    page_anchors = anchors.get(page_index, [])
                    if page_anchors and not any(anchor in page_text for anchor in page_anchors) and ocr:
                        ocr_result = get_ocr_words(page_index)
                        if ocr_result is not None:
                            page_text = re.sub(r"\s+", "", ocr_result[0]).casefold()
                    if not page_anchors or not any(anchor in page_text for anchor in page_anchors):
                        raise ValueError(f"input PDF does not match the template text anchor on page {page_index + 1}")
            fields = []
            for cell in cells:
                page_index = int(cell["page_index"])
                page = document[page_index]
                bbox = tuple(float(number) for number in cell["bbox"])
                value = " ".join(page.text_in_rect(Rect(*bbox)).split())
                extraction_method = "embedded_text"
                value_status = "present" if value else "blank"
                if not value and ocr:
                    ocr_result = get_ocr_words(page_index)
                    if ocr_result is None:
                        value_status = "unreadable"
                        extraction_method = "ocr_unavailable"
                    else:
                        _, spans = ocr_result
                        x0, y0, x1, y1 = bbox
                        words = []
                        for span in spans:
                            sx0, sy0, sx1, sy1 = span["bbox"]
                            intersection = max(0.0, min(x1, sx1) - max(x0, sx0)) * max(
                                0.0, min(y1, sy1) - max(y0, sy0),
                            )
                            span_area = max(0.0, sx1 - sx0) * max(0.0, sy1 - sy0)
                            if span_area and (intersection / span_area >= 0.5 or
                                              (x0 <= (sx0 + sx1) / 2 <= x1
                                               and y0 <= (sy0 + sy1) / 2 <= y1)):
                                words.append(str(span["text"]))
                        value = " ".join(words)
                        value_status = "present" if value else "blank"
                        extraction_method = "tesseract_ocr"
                fields.append({
                    "candidate_id": cell["candidate_id"], "page_index": page_index,
                    "value_type_candidate": cell["value_type_guess"], "value": value or None,
                    "value_status": value_status,
                    "value_extraction_method": extraction_method,
                    "description_candidate": cell["label_text_candidate"],
                    "evidence": [{"bbox": cell["bbox"], "coordinate_space": cell["coordinate_space"]}],
                    "mapping_review_status": "review_required",
                })
    except Exception:
        raise
    return {
        "contract_version": "1", "operation": "read_intake_cells",
        "status": "partial" if issues else "complete",
        "document": {"template_sha256": template_sha256, "input_sha256": input_sha,
                     "page_count": expected_pages, "extractor_version": version},
        "fields": fields, "semantic_mapping_status": "review_required",
        "tax_validation_status": "not_implemented", "issues": issues,
    }


def _rendered_xfa_geometry_by_candidate(
    db: sqlite3.Connection, template_sha256: str,
) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {}
    for geometry in db.execute(
        "SELECT candidate_id,renderer,renderer_version,page_index,x0,y0,x1,y1,"
        "page_width_points,page_height_points,coordinate_space,css_pixels_per_pdf_point,"
        "pdfjs_field_id,source_label,input_pdf_sha256,extraction_method,review_status "
        "FROM intake_xfa_rendered_geometry WHERE sha256=? ORDER BY candidate_id,page_index",
        (template_sha256,),
    ):
        result.setdefault(geometry[0], []).append({
            "renderer": geometry[1], "renderer_version": geometry[2],
            "page_index": geometry[3], "bbox": [geometry[4], geometry[5], geometry[6], geometry[7]],
            "page_size_points": [geometry[8], geometry[9]],
            "coordinate_space": geometry[10], "css_pixels_per_pdf_point": geometry[11],
            "pdfjs_field_id": geometry[12], "source_label": geometry[13],
            "input_pdf_sha256": geometry[14], "extraction_method": geometry[15],
            "review_status": geometry[16],
        })
    return result


def _source_xfa_candidates(database_path: Path | str, template_sha256: str,
                           candidate_ids: Sequence[str] | None = None
                           ) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    if not re.fullmatch(r"[a-f0-9]{64}", template_sha256):
        raise ValueError("template_sha256 must be a lowercase SHA-256 digest")
    with sqlite3.connect(database_path) as db:
        db.row_factory = sqlite3.Row
        columns = {row[1] for row in db.execute("PRAGMA table_info(intake_documents)")}
        if "xfa_template_sha256" not in columns:
            db.execute("ALTER TABLE intake_documents ADD COLUMN xfa_template_sha256 TEXT")
        document = db.execute(
            "SELECT sha256,source_path,page_count,has_xfa,xfa_template_sha256 "
            "FROM intake_documents WHERE sha256=?",
            (template_sha256,),
        ).fetchone()
        if document is None or not document["has_xfa"]:
            raise ValueError("template hash is not an XFA document in generic intake")
        if not document["xfa_template_sha256"]:
            source = Path(document["source_path"])
            if not source.is_file():
                raise ValueError("template XFA fingerprint is missing and the original source PDF is unavailable")
            if hashlib.sha256(source.read_bytes()).hexdigest() != template_sha256:
                raise ValueError("stored original PDF no longer matches its intake hash")
            fingerprint = _xfa_template_fingerprint(PdfReader(source, strict=True))
            db.execute("UPDATE intake_documents SET xfa_template_sha256=? WHERE sha256=?",
                       (fingerprint, template_sha256))
            document = dict(document)
            document["xfa_template_sha256"] = fingerprint
        query = (
            "SELECT c.candidate_id,c.source_ref,c.value_type_candidate,c.value_type_method,c.review_status,c.pdf_binding_status,"
            "c.printed_identifier,c.identifier_kind,c.printed_option_identifier,c.occurrence_candidate,"
            "x.dataset_path_candidate,x.dataset_match_status,x.bind_match,x.input_type,x.control_type,"
            "x.format_picture,x.max_length,"
            "x.control_states_json,x.options_json,"
            "x.access,x.pdf_field_candidates_json,"
            "l.language,l.description_candidate,l.fill_instruction_candidate,l.localization_language_method,"
            "w.control_index,k.field_name,k.field_type,k.page_index,"
            "k.x0,k.y0,k.x1,k.y1,k.pdf_x0,k.pdf_y0,k.pdf_x1,k.pdf_y1,"
            "k.display_x0,k.display_y0,k.display_x1,k.display_y1 "
            "FROM intake_field_candidates c "
            "JOIN intake_xfa_fields x ON x.sha256=c.sha256 AND x.field_index=c.source_index "
            "LEFT JOIN intake_field_localizations l USING(sha256,candidate_id) "
            "LEFT JOIN intake_field_widgets w USING(sha256,candidate_id) "
            "LEFT JOIN intake_controls k USING(sha256,control_index) "
            "WHERE c.sha256=? AND c.source_kind='xfa'"
        )
        params: list[Any] = [template_sha256]
        if candidate_ids is not None:
            if not candidate_ids or any(not isinstance(item, str) or not item for item in candidate_ids):
                raise ValueError("candidate_ids must be a non-empty list of strings")
            if len(set(candidate_ids)) != len(candidate_ids):
                raise ValueError("candidate_ids must not contain duplicates")
            query += " AND c.candidate_id IN (" + ",".join("?" for _ in candidate_ids) + ")"
            params.extend(candidate_ids)
        query += " ORDER BY c.source_index"
        rows = [dict(row) for row in db.execute(query, params)]
        rendered_geometry_by_candidate = _rendered_xfa_geometry_by_candidate(db, template_sha256)
        all_paths = db.execute(
            "SELECT x.dataset_path_candidate,x.dataset_match_status,x.input_type,x.control_type,"
            "x.format_picture,x.access,x.pdf_field_candidates_json,x.max_length,x.options_json,"
            "c.pdf_binding_status,x.widget_indices_json FROM intake_xfa_fields x "
            "JOIN intake_field_candidates c ON c.sha256=x.sha256 AND c.source_index=x.field_index "
            "AND c.source_kind='xfa' WHERE x.sha256=? AND x.dataset_path_candidate IS NOT NULL",
            (template_sha256,),
        ).fetchall()
        instance_rows = db.execute(
            "SELECT c.source_ref,c.occurrence_candidate,x.dataset_match_status,x.input_type,"
            "x.control_type,x.pdf_field_candidates_json,x.widget_indices_json "
            "FROM intake_field_candidates c JOIN intake_xfa_fields x "
            "ON x.sha256=c.sha256 AND x.field_index=c.source_index "
            "WHERE c.sha256=? AND c.source_kind='xfa' "
            "AND x.dataset_match_status='ambiguous_name_candidates'",
            (template_sha256,),
        ).fetchall()
        native_controls = {
            row[0]: (row[1], row[2]) for row in db.execute(
                "SELECT control_index,field_name,field_type FROM intake_controls WHERE sha256=?",
                (template_sha256,),
            )
        }
        printed_references_by_candidate = _load_field_printed_references(db, template_sha256)
    found = {row["candidate_id"] for row in rows}
    if candidate_ids is not None and found != set(candidate_ids):
        raise ValueError("one or more requested candidates are missing or are not XFA fields")
    if not rows:
        raise ValueError("the selected template has no XFA field candidates")
    fields_by_id: dict[str, dict[str, Any]] = {}
    for row in rows:
        field = fields_by_id.setdefault(row["candidate_id"], {
            key: row[key] for key in (
                "candidate_id", "source_ref", "value_type_candidate", "value_type_method", "review_status",
                "pdf_binding_status", "dataset_path_candidate", "dataset_match_status", "bind_match",
                "input_type", "control_type", "format_picture", "access", "language", "description_candidate",
                "max_length",
                "localization_language_method",
                "printed_identifier", "identifier_kind", "printed_option_identifier",
                "occurrence_candidate", "fill_instruction_candidate",
            )
        })
        field["printed_reference_candidates"] = printed_references_by_candidate.get(
            row["candidate_id"], [],
        )
        field["rendered_geometry_candidates"] = rendered_geometry_by_candidate.get(
            row["candidate_id"], [],
        )
        field["candidate_role"], field["candidate_role_method"] = _candidate_role(
            "xfa", row["control_type"],
        )
        if "pdf_field_candidates" not in field:
            field["pdf_field_candidates"] = json.loads(row["pdf_field_candidates_json"] or "[]")
            field["control_states"] = json.loads(row["control_states_json"] or "[]")
            field["options"] = json.loads(row["options_json"] or "[]")
            field["widgets"] = []
        if row["control_index"] is not None:
            field["widgets"].append({
                "control_index": row["control_index"], "field_name": row["field_name"],
                "field_type": row["field_type"], "page_index": row["page_index"],
                "bbox": [row["x0"], row["y0"], row["x1"], row["y1"]],
                "coordinate_space": "pymupdf_page_top_left_points",
                "pdf_user_bbox": _nullable_bbox([row["pdf_x0"], row["pdf_y0"],
                                                  row["pdf_x1"], row["pdf_y1"]]),
                "pdf_user_bbox_coordinate_space": (
                    "pdf_user_space_bottom_left_points" if row["pdf_x0"] is not None else None
                ),
                "display_bbox": _nullable_bbox([row["display_x0"], row["display_y0"],
                                                row["display_x1"], row["display_y1"]]),
                "display_bbox_coordinate_space": (
                    "crop_relative_top_left_rotated_pdf_points"
                    if row["display_x0"] is not None else None
                ),
            })
    fields = list(fields_by_id.values())
    repeated_native_instances: dict[tuple[str, int], str] = {}
    repeated_groups: dict[str, list[sqlite3.Row]] = {}
    for instance in instance_rows:
        repeated_groups.setdefault(instance[0], []).append(instance)
    for source_ref, instances in repeated_groups.items():
        instances = sorted(instances, key=lambda item: item[1])
        native_paths = [json.loads(item[5] or "[]") for item in instances]
        widget_lists = [json.loads(item[6] or "[]") for item in instances]
        if (len(instances) < 2
                or [item[1] for item in instances] != list(range(len(instances)))
                or len({tuple(paths) for paths in native_paths}) != 1
                or len({tuple(indices) for indices in widget_lists}) != 1):
            continue
        paths = native_paths[0]
        indices = widget_lists[0]
        if (len(paths) != len(instances) or len(indices) != len(instances)
                or len(set(paths)) != len(paths) or len(set(indices)) != len(indices)
                or any(_canonical_xfa_path(path) != source_ref for path in paths)):
            continue
        controls = {control_index: native_controls.get(control_index)
                    for control_index in indices}
        if (any(value is None or str(value[1]).casefold() != "text" for value in controls.values())
                or {value[0] for value in controls.values()} != set(paths)):
            continue
        ordered_paths = sorted(paths)
        if any(
            not (match := re.search(r"\[(\d+)\]$", path.rsplit(".", 1)[-1]))
            or int(match.group(1)) != occurrence
            for occurrence, path in enumerate(ordered_paths)
        ):
            continue
        repeated_native_instances.update({
            (source_ref, occurrence): path
            for occurrence, path in enumerate(ordered_paths)
        })
    for field in fields:
        native_instance = repeated_native_instances.get(
            (field["source_ref"], field["occurrence_candidate"]),
        )
        if native_instance is None:
            continue
        field["pdf_field_candidates"] = [native_instance]
        field["widgets"] = [
            widget for widget in field["widgets"] if widget["field_name"] == native_instance
        ]
        if len(field["widgets"]) == 1:
            field["pdf_binding_status"] = "unique_widget_path_candidate"
    path_counts: dict[str, int] = {}
    path_rows: dict[str, list[sqlite3.Row]] = {}
    path_max_lengths: dict[str, int] = {}
    enum_choice_path_counts: dict[str, int] = {}
    for row in all_paths:
        if row[1] == "unique_name_candidate" and row[2] == "enum" and row[3] == "choiceList":
            enum_choice_path_counts[row[0]] = enum_choice_path_counts.get(row[0], 0) + 1
    native_fields: Mapping[str, Any] = {}
    if any(count > 1 for count in enum_choice_path_counts.values()):
        source_sha, _, native_fields = _pdf_fields(document["source_path"], allow_xfa=True)
        if source_sha != template_sha256:
            raise ValueError("stored original PDF no longer matches its intake hash")
    for path_row in all_paths:
        candidate_path, match_status = path_row[0], path_row[1]
        if candidate_path is not None and path_row[7] is not None:
            path_max_lengths[candidate_path] = min(
                path_max_lengths.get(candidate_path, int(path_row[7])), int(path_row[7]),
            )
        if match_status == "unique_name_candidate":
            path_counts[candidate_path] = path_counts.get(candidate_path, 0) + 1
            path_rows.setdefault(candidate_path, []).append(path_row)
    for field in fields:
        if field["dataset_path_candidate"] in path_max_lengths:
            field["max_length"] = min(
                int(field["max_length"]) if field["max_length"] is not None
                else path_max_lengths[field["dataset_path_candidate"]],
                path_max_lengths[field["dataset_path_candidate"]],
            )
    shared_pdf_fields: dict[str, list[str]] = {}
    shared_path_writable: dict[str, bool] = {}
    for candidate_path, duplicate_rows in path_rows.items():
        if len(duplicate_rows) < 2:
            continue
        input_types = {row[2] for row in duplicate_rows}
        control_types = {row[3] for row in duplicate_rows}
        format_pictures = {row[4] for row in duplicate_rows}
        names = [name for row in duplicate_rows for name in json.loads(row[6] or "[]")]
        leaf = _path_parts(candidate_path)[-1]
        supported_input_type = (
            len(input_types) == 1
            and input_types.issubset({"text", "decimal", "integer", "identifier"})
        )
        # Some CRA forms expose the same XFA dataset value on multiple printed
        # copies through separate native choice widgets (T4 province of
        # employment is one example). Accept that mirror only when every
        # widget's XFA saved values match its native PDF export values exactly.
        choice_mappings = []
        if input_types == {"enum"} and control_types == {"choiceList"}:
            for row in duplicate_rows:
                names_for_row = json.loads(row[6] or "[]")
                widget_indices = json.loads(row[10] or "[]")
                options = json.loads(row[8] or "[]")
                synthetic = {
                    "input_type": row[2], "control_type": row[3],
                    "dataset_match_status": row[1], "pdf_binding_status": row[9],
                    "pdf_field_candidates": names_for_row,
                    "widgets": [{"control_index": index} for index in widget_indices],
                    "options": options,
                }
                native_name = _xfa_choice_list_pdf_mapping(
                    synthetic, native_fields,
                    allow_exact_saved_values=True,
                )
                if native_name is None:
                    choice_mappings = []
                    break
                choice_mappings.append(native_name)
        supported_shared_choice = (
            len(choice_mappings) == len(duplicate_rows)
            and len(set(choice_mappings)) == len(choice_mappings)
            and len({tuple(option.get("option_value") for option in json.loads(row[8] or "[]"))
                     for row in duplicate_rows}) == 1
        )
        supported_identifier_picture = (
            input_types != {"identifier"}
            or (len(format_pictures) == 1
                and isinstance(next(iter(format_pictures)), str)
                and re.fullmatch(r"text\{(?:9\s*){2,32}\}", next(iter(format_pictures))))
        )
        if ((supported_input_type and supported_identifier_picture
                and len(control_types) == 1 and control_types.issubset({"textEdit", "numericEdit"})
                and len(names) == len(duplicate_rows) and len(set(names)) == len(names)
                and all(re.sub(r"\[\d+\]$", "", _split_escaped_path(name)[-1]) == leaf
                        for name in names)) or supported_shared_choice):
            shared_pdf_fields[candidate_path] = names
            shared_path_writable[candidate_path] = any(
                row[5] not in {"readOnly", "protected"} for row in duplicate_rows
            )
    if any((field["input_type"] == "enum" and field["control_type"] == "choiceList")
           or (field["input_type"] == "boolean" and field["control_type"] == "checkButton"
               and field["pdf_binding_status"] == "unique_widget_path_candidate"
               and len(field["widgets"]) == 1
               and str(field["widgets"][0].get("field_type", "")).casefold() == "radiobutton")
           for field in fields):
        if not native_fields:
            source_sha, _, native_fields = _pdf_fields(document["source_path"], allow_xfa=True)
            if source_sha != template_sha256:
                raise ValueError("stored original PDF no longer matches its intake hash")
    else:
        native_fields = {}
    for field in fields:
        if (field["dataset_match_status"] == "explicit_no_bind"
                and field["bind_match"] == "none"
                and field["pdf_binding_status"] == "unique_widget_path_candidate"
                and len(field["pdf_field_candidates"]) == 1
                and len(field["widgets"]) == 1
                and field["input_type"] in {"text", "decimal", "integer", "percentage", "identifier", "date"}
                and field["control_type"] in {"textEdit", "numericEdit", "dateTimeEdit"}):
            field["path_status"] = "native_candidate"
        elif (field["dataset_match_status"] != "unique_name_candidate"
              and field["input_type"] == "boolean"
              and field["control_type"] == "checkButton"
              and field["pdf_binding_status"] == "unique_widget_path_candidate"
              and len(field["pdf_field_candidates"]) == 1
              and len(field["widgets"]) == 1
              and field["widgets"][0].get("field_type", "").casefold() == "checkbox"):
            field["path_status"] = "native_checkbox_candidate"
        elif (field["dataset_match_status"] != "unique_name_candidate"
                and field["input_type"] == "boolean"
                and field["control_type"] == "checkButton"
                and field["pdf_binding_status"] == "unique_widget_path_candidate"
                and len(field["pdf_field_candidates"]) == 1
                and len(field["widgets"]) == 1
                and field["widgets"][0].get("field_type", "").casefold() == "radiobutton"
                and _native_xfa_radio_option_mapping(document["source_path"], field, native_fields)
                is not None):
            field["path_status"] = "native_radio_option_candidate"
        elif (field["dataset_match_status"] != "unique_name_candidate"
                or not field["dataset_path_candidate"]):
            field["path_status"] = "unsupported"
        elif field["dataset_path_candidate"] in shared_pdf_fields:
            shared_path = field["dataset_path_candidate"]
            field["path_status"] = (
                "shared_protected_mirror" if field["access"] in {"readOnly", "protected"} else
                "shared_candidate" if shared_path_writable[shared_path] else
                "shared_readonly_candidate"
            )
            field["shared_pdf_field_candidates"] = shared_pdf_fields[field["dataset_path_candidate"]]
        elif field["input_type"] in {"text", "decimal", "integer"}:
            field["path_status"] = "candidate"
        # Accept only the observed ISO text mask for a generic date writer;
        # arbitrary XFA date widgets may use a different storage convention.
        elif (field["input_type"] == "date" and field["control_type"] == "textEdit"
              and field["format_picture"] == "text{9999-99-99}"
              and field["pdf_binding_status"] == "unique_widget_path_candidate"
              and len(field["pdf_field_candidates"]) == 1 and len(field["widgets"]) == 1):
            field["path_status"] = "candidate"
        elif (field["input_type"] == "boolean" and field["control_type"] == "exclusiveGroup"
              and len(field["control_states"]) == 2
              and all(isinstance(state.get("value"), str) for state in field["control_states"])
              and len({state["value"] for state in field["control_states"]}) == 2):
            field["path_status"] = "choice_candidate"
        elif (field["input_type"] == "enum" and field["control_type"] == "choiceList"
              and _xfa_choice_list_pdf_mapping(field, native_fields) is not None):
            field["path_status"] = "choice_list_candidate"
            field["native_choice_pdf_field"] = field["pdf_field_candidates"][0]
        else:
            field["path_status"] = "unsupported"
        if (field["access"] == "readOnly"
                and field["path_status"] != "shared_protected_mirror"):
            field["path_status"] = "unsupported"
        elif (field["access"] == "protected"
              and field["path_status"] != "shared_protected_mirror"):
            field["path_status"] = "unsupported"
        elif (field["dataset_path_candidate"] is not None
              and field["path_status"] not in {
                  "shared_candidate", "shared_readonly_candidate", "shared_protected_mirror",
              }
              and path_counts.get(field["dataset_path_candidate"], 0) > 1):
            field["path_status"] = "duplicate_candidate"
    if candidate_ids is not None:
        fields.sort(key=lambda field: candidate_ids.index(field["candidate_id"]))
    return dict(document), fields


def _xfa_choice_list_pdf_mapping(field: Mapping[str, Any],
                                 native_fields: Mapping[str, Any], *,
                                 allow_exact_saved_values: bool = False) -> str | None:
    """Accept only XFA choice lists whose ordered exports match a native PDF choice field."""
    if (field.get("input_type") != "enum" or field.get("control_type") != "choiceList"
            or field.get("dataset_match_status") != "unique_name_candidate"
            or field.get("pdf_binding_status") != "unique_widget_path_candidate"
            or len(field.get("pdf_field_candidates", [])) != 1
            or len(field.get("widgets", [])) != 1):
        return None
    options = field.get("options", [])
    paired_labels = all(
        option.get("mapping_status") == "mapped_by_xfa_saved_item_order"
        and option.get("extraction_method") == "xfa-saved-values-labels-paired-order-v1"
        and isinstance(option.get("option_label"), str)
        for option in options
    )
    exact_saved_values = allow_exact_saved_values and all(
        option.get("mapping_status") == "saved_value_without_label"
        and option.get("extraction_method") == "xfa-saved-values-only-v1"
        for option in options
    )
    if (not options or not (paired_labels or exact_saved_values)
            or any(not isinstance(option.get("option_value"), str) for option in options)):
        return None
    option_values = [option["option_value"] for option in options]
    if len(set(option_values)) != len(option_values):
        return None
    name = field["pdf_field_candidates"][0]
    native = native_fields.get(name)
    if native is None or str(native.get("/FT")) != "/Ch":
        return None
    flags = int(native.get("/Ff", 0))
    if flags & (1 << 18) or flags & (1 << 21):
        return None
    raw_options = native.get("/Opt")
    if not raw_options or len(raw_options) != len(options):
        return None
    native_options: list[tuple[str, str]] = []
    for raw_option in raw_options:
        raw_option = raw_option.get_object() if hasattr(raw_option, "get_object") else raw_option
        if isinstance(raw_option, (list, tuple)):
            if len(raw_option) != 2:
                return None
            export, label = raw_option
            export = export.get_object() if hasattr(export, "get_object") else export
            label = label.get_object() if hasattr(label, "get_object") else label
            native_options.append((str(export), str(label)))
        else:
            value = str(raw_option)
            native_options.append((value, value))
    for xfa_option, (pdf_export, pdf_label) in zip(options, native_options, strict=True):
        same_export = (xfa_option["option_value"] == pdf_export
                       or (exact_saved_values and not xfa_option["option_value"].strip()
                           and not pdf_export.strip()))
        if (not same_export
                or (paired_labels and xfa_option["option_label"].strip() != pdf_label.strip())):
            return None
    return name


def _xfa_template_fingerprint(reader: PdfReader) -> str:
    root = reader.trailer["/Root"].get_object()
    acro = root.get("/AcroForm")
    acro = acro.get_object() if hasattr(acro, "get_object") else acro
    packets = acro.get("/XFA") if acro else None
    packets = packets.get_object() if hasattr(packets, "get_object") else packets
    if not isinstance(packets, (list, tuple)) or len(packets) % 2:
        raise ValueError("input PDF has no readable XFA packet array")
    for packet_index in range(0, len(packets), 2):
        if str(packets[packet_index]) == "template":
            stream = packets[packet_index + 1].get_object()
            if hasattr(stream, "get_data"):
                return hashlib.sha256(stream.get_data()).hexdigest()
    raise ValueError("input PDF has no XFA template packet")


def _xfa_radio_pdf_mapping(pdf_path: Path | str, field: Mapping[str, Any]
                           ) -> tuple[str, dict[str, str]] | None:
    """Derive a radio export-to-appearance map only when /Opt and XFA exports align exactly."""
    if (field.get("path_status") != "choice_candidate"
            or field.get("control_type") != "exclusiveGroup"
            or len(field.get("control_states", [])) != 2
            or len(field.get("pdf_field_candidates", [])) != 1
            or len(field.get("widgets", [])) != 2):
        return None
    pdf_field_name = field["pdf_field_candidates"][0]
    reader = PdfReader(pdf_path, strict=True)
    native = (reader.get_fields() or {}).get(pdf_field_name)
    if native is None or str(native.get("/FT")) != "/Btn":
        return None
    xfa_values = [str(state.get("value")) for state in field["control_states"]]
    options = [str(option) for option in (native.get("/Opt") or [])]
    if options != xfa_values or len(set(xfa_values)) != 2:
        return None
    field_object = native.indirect_reference.get_object()
    kids = field_object.get("/Kids") or []
    if len(kids) != 2:
        return None
    on_states: list[str] = []
    for reference in kids:
        kid = reference.get_object()
        normal = kid.get("/AP", {}).get("/N", {})
        widget_states = [str(state) for state in normal.keys() if str(state) != "/Off"]
        if len(widget_states) != 1:
            return None
        on_states.append(widget_states[0])
    if len(set(on_states)) != 2:
        return None
    declared = {str(state) for state in (native.get("/_States_") or [])}
    if not set(on_states).issubset(declared):
        return None
    return pdf_field_name, {
        "xfa_on": xfa_values[0], "xfa_off": xfa_values[1],
        "pdf_on": on_states[0], "pdf_off": on_states[1],
        "widget_kind": "radio_group",
    }


def _read_xfa_candidates(pdf_path: Path | str, document: Mapping[str, Any],
                         fields: Sequence[dict[str, Any]]) -> tuple[
                             str, dict[str, str | None], dict[str, str],
                         ]:
    path = Path(pdf_path)
    raw = path.read_bytes()
    input_sha = hashlib.sha256(raw).hexdigest()
    reader = PdfReader(path, strict=True)
    if reader.is_encrypted and not reader.decrypt(""):
        raise ValueError("encrypted PDF cannot be opened with the empty password")
    if len(reader.pages) != document["page_count"]:
        raise ValueError("input page count differs from the hash-pinned XFA template")
    if _xfa_template_fingerprint(reader) != document["xfa_template_sha256"]:
        raise ValueError("input XFA template packet differs from the hash-pinned source")
    eligible = [field for field in fields if field["path_status"] in {
        "candidate", "shared_candidate", "shared_readonly_candidate", "choice_candidate",
        "choice_list_candidate", "shared_protected_mirror",
    }]
    dataset_paths = list(dict.fromkeys(field["dataset_path_candidate"] for field in eligible))
    values, path_errors = read_xfa_values_with_errors(
        path, dataset_paths,
    ) if dataset_paths else ({}, {})
    return input_sha, values, path_errors


def _native_xfa_checkbox_read(
    pdf_path: Path | str, field: Mapping[str, Any], native_fields: Mapping[str, Any],
) -> tuple[str, list[dict[str, Any]]] | None:
    """Read an XFA checkbox only when its unique PDF widget represents its current state."""
    states = field.get("control_states", [])
    if (field.get("path_status") not in {"duplicate_candidate", "native_checkbox_candidate"}
            or field.get("control_type") != "checkButton"
            or field.get("value_type_candidate") != "boolean"
            or field.get("pdf_binding_status") != "unique_widget_path_candidate"
            or len(states) < 2 or len(field.get("pdf_field_candidates", [])) != 1
            or len(field.get("widgets", [])) != 1
            or str(field["widgets"][0].get("field_type", "")).casefold() != "checkbox"):
        return None
    default_states = [state for state in states if state.get("is_default")]
    on_states = [state for state in states if not state.get("is_default")]
    if (len(default_states) != 1 or not on_states
            or any(not isinstance(state.get("value"), str) for state in states)):
        return None

    native_name = field["pdf_field_candidates"][0]
    native = native_fields.get(native_name)
    if native is None or str(native.get("/FT")) != "/Btn":
        return None
    field_object = native.indirect_reference.get_object()
    annotations = field_object.get("/Kids") or [native.indirect_reference]
    if len(annotations) != 1:
        return None
    annotation = annotations[0].get_object()
    appearance = annotation.get("/AP")
    appearance = appearance.get_object() if hasattr(appearance, "get_object") else appearance
    normal = appearance.get("/N") if appearance else None
    normal = normal.get_object() if hasattr(normal, "get_object") else normal
    if normal is None:
        return None
    pdf_on_states = [str(state) for state in normal.keys() if str(state) != "/Off"]
    declared = {str(state) for state in (native.get("/_States_") or [])}
    if (len(pdf_on_states) != 1 or pdf_on_states[0] not in declared
            or "/Off" not in declared):
        return None
    pdf_on, pdf_off = pdf_on_states[0], "/Off"
    matching_on = [state for state in on_states
                   if state["value"].lstrip("/") == pdf_on.lstrip("/")]
    if len(matching_on) != 1 or pdf_off != "/Off":
        return None
    xfa_on, xfa_off = matching_on[0]["value"], default_states[0]["value"]
    if xfa_on == xfa_off:
        return None
    try:
        _validate_widget_geometry(pdf_path, [{
            "source_ref": native_name,
            "widgets": [{"page_index": field["widgets"][0]["page_index"],
                         "bbox": field["widgets"][0]["bbox"]}],
        }])
    except ValueError:
        return None

    appearance = annotation.get("/AS")
    appearance = None if appearance is None else str(appearance)
    raw_value = native.get("/V")
    raw_value = None if raw_value is None else str(raw_value)
    if raw_value in {None, pdf_off} and appearance == pdf_off:
        value = xfa_off
    elif raw_value == pdf_on and appearance == pdf_on:
        value = xfa_on
    else:
        return None
    mapped_states = []
    for state in states:
        is_native_default = bool(state.get("is_default"))
        is_native_on = state["value"] == xfa_on
        mapped_states.append({
            "value": state["value"], "label": state.get("label"),
            "mapping_status": ("matched_native_checkbox_appearance" if is_native_default or is_native_on
                               else "xfa_state_not_represented_by_native_widget"),
            "extraction_method": "xfa-native-checkbox-appearance-v1",
            "pdf_option_export": pdf_off if is_native_default else pdf_on if is_native_on else None,
        })
    return value, mapped_states


def _native_xfa_radio_option_mapping(
    pdf_path: Path | str, field: Mapping[str, Any], native_fields: Mapping[str, Any],
) -> dict[str, Any] | None:
    """Verify one XFA radio option leaf against its exact ordered native radio kid."""
    if (field.get("input_type") != "boolean" or field.get("control_type") != "checkButton"
            or field.get("dataset_match_status") == "unique_name_candidate"
            or field.get("pdf_binding_status") != "unique_widget_path_candidate"
            or len(field.get("pdf_field_candidates", [])) != 1
            or len(field.get("widgets", [])) != 1
            or str(field["widgets"][0].get("field_type", "")).casefold() != "radiobutton"):
        return None
    path_match = re.fullmatch(
        r"(.+)\.(?:Option\d+|Yes|No|Oui|Non)",
        str(field.get("source_ref") or ""),
    )
    if path_match is None:
        return None
    native_name = field["pdf_field_candidates"][0]
    if _canonical_xfa_path(native_name) != path_match.group(1):
        return None
    native = native_fields.get(native_name)
    if native is None or str(native.get("/FT")) != "/Btn":
        return None
    flags = int(native.get("/Ff", 0))
    if not flags & (1 << 15) or flags & (1 << 16):
        return None
    field_object = native.indirect_reference.get_object()
    kids = field_object.get("/Kids") or []
    options = native.get("/Opt") or []
    if len(kids) < 2 or len(options) != len(kids):
        return None
    states = field.get("control_states", [])
    if (len(states) != 1 or not isinstance(states[0].get("value"), str)
            or states[0].get("is_default")):
        return None
    state_value = states[0]["value"].lstrip("/")
    matching_indices = []
    for index, raw_option in enumerate(options):
        option = raw_option.get_object() if hasattr(raw_option, "get_object") else raw_option
        if isinstance(option, (list, tuple)):
            if len(option) != 2:
                continue
            option = option[0]
            option = option.get_object() if hasattr(option, "get_object") else option
        if str(option).lstrip("/") == state_value:
            matching_indices.append(index)
    if len(matching_indices) != 1:
        return None
    option_index = matching_indices[0]

    kid_ids = [reference.idnum for reference in kids]
    on_states = []
    for reference in kids:
        kid = reference.get_object()
        appearance = kid.get("/AP")
        appearance = appearance.get_object() if hasattr(appearance, "get_object") else appearance
        normal = appearance.get("/N") if appearance else None
        normal = normal.get_object() if hasattr(normal, "get_object") else normal
        if normal is None:
            return None
        on = [str(value) for value in normal.keys() if str(value) != "/Off"]
        if len(on) != 1:
            return None
        on_states.append(on[0])
    declared = {str(value) for value in (native.get("/_States_") or [])}
    if len(set(on_states)) != len(kids) or not set(on_states).issubset(declared):
        return None
    observed = [
        widget for widget in _read_native_widgets(pdf_path, native_fields)
        if str(widget["field_name"]) == native_name
    ]
    if [int(item["xref"]) for item in observed] != kid_ids:
        return None
    widget = field["widgets"][0]
    observed_widget = observed[option_index]
    page_index = int(observed_widget["page_index"])
    bbox = observed_widget["bbox"]
    expected_bbox = widget.get("bbox") or []
    if (len(expected_bbox) != 4 or page_index != int(widget["page_index"])
            or any(abs(actual - float(expected)) > 0.5
                   for actual, expected in zip(
                       bbox, expected_bbox, strict=True,
                   ))):
        return None
    return {"native_name": native_name, "option_index": option_index,
            "on_states": on_states, "kid_xrefs": kid_ids}


def _xfa_shared_checkbox_group(
    pdf_path: Path | str, fields: Sequence[Mapping[str, Any]], dataset_path: str,
) -> list[dict[str, str]] | None:
    """Return a verified global XFA checkbox group with one native widget per option."""
    members = [field for field in fields
               if field.get("dataset_path_candidate") == dataset_path]
    if len(members) < 2:
        return None
    _, _, native_fields = _pdf_fields(pdf_path, allow_xfa=True)
    result: list[dict[str, str]] = []
    default_values: set[str] = set()
    claimed_states: list[str] = []
    for field in members:
        states = field.get("control_states", [])
        widgets = field.get("widgets", [])
        native_names = field.get("pdf_field_candidates", [])
        if (field.get("dataset_match_status") != "unique_name_candidate"
                or field.get("bind_match") != "global"
                or field.get("control_type") != "checkButton"
                or field.get("input_type") not in {"boolean", "enum"}
                or field.get("access") in {"readOnly", "protected"}
                or len(widgets) != 1 or len(native_names) != 1
                or widgets[0].get("field_type", "").casefold() != "checkbox"):
            return None
        defaults = [state for state in states if state.get("is_default")]
        nondefaults = [state for state in states if not state.get("is_default")]
        if (len(defaults) != 1 or not nondefaults
                or any(not isinstance(state.get("value"), str) for state in states)):
            return None
        default_value = defaults[0]["value"]
        default_values.add(default_value)
        native_name = native_names[0]
        native = native_fields.get(native_name)
        if native is None or str(native.get("/FT")) != "/Btn":
            return None
        field_object = native.indirect_reference.get_object()
        annotations = field_object.get("/Kids") or [native.indirect_reference]
        if len(annotations) != 1:
            return None
        annotation = annotations[0].get_object()
        appearance = annotation.get("/AP")
        appearance = appearance.get_object() if hasattr(appearance, "get_object") else appearance
        normal = appearance.get("/N") if appearance else None
        normal = normal.get_object() if hasattr(normal, "get_object") else normal
        if normal is None:
            return None
        pdf_on_values = [str(state) for state in normal.keys() if str(state) != "/Off"]
        declared = {str(state) for state in (native.get("/_States_") or [])}
        if len(pdf_on_values) != 1 or pdf_on_values[0] not in declared or "/Off" not in declared:
            return None
        pdf_on = pdf_on_values[0]
        matching_on = [state["value"] for state in nondefaults
                       if state["value"].lstrip("/") == pdf_on.lstrip("/")]
        if len(matching_on) != 1:
            return None
        try:
            _validate_widget_geometry(pdf_path, [{
                "source_ref": native_name,
                "widgets": [{"page_index": widgets[0]["page_index"],
                             "bbox": widgets[0]["bbox"]}],
            }])
        except (KeyError, ValueError):
            return None
        result.append({
            "pdf_field_name": native_name,
            "option_value": matching_on[0],
            "xfa_on": matching_on[0],
            "xfa_off": default_value,
            "pdf_on": pdf_on,
            "pdf_off": "/Off",
        })
        claimed_states.extend(state["value"] for state in nondefaults)
    if len(default_values) != 1:
        return None
    # A scalar state claimed by multiple XFA controls is ambiguous, even if the
    # native widgets happen to expose distinct PDF export names.
    if len(set(claimed_states)) != len(claimed_states):
        for widget in result:
            if claimed_states.count(widget["option_value"]) != 1:
                widget["ambiguous_option_state"] = "true"
    return result


def _native_xfa_value_fallback_candidate(field: Mapping[str, Any]) -> bool:
    """Allow a typed XFA control to use its unique native text widget when no bind exists."""
    native_names = field.get("pdf_field_candidates", [])
    widgets = field.get("widgets", [])
    exact_native_path = (
        len(native_names) == 1
        and _canonical_xfa_path(str(native_names[0])) == field.get("source_ref")
    )
    uniquely_located_unbound_cell = (
        field.get("dataset_match_status") == "ambiguous_name_candidates"
        and exact_native_path
    )
    return (
        field.get("path_status") == "unsupported"
        and (field.get("dataset_match_status") == "unique_name_candidate"
             or uniquely_located_unbound_cell)
        and field.get("bind_match") is None
        and field.get("bind_ref") is None
        and field.get("control_type") in {"textEdit", "numericEdit"}
        and field.get("input_type") in {"text", "decimal", "integer", "percentage", "identifier", "date"}
        and field.get("value_type_candidate") in {"text", "decimal", "integer", "percentage", "identifier", "date"}
        and field.get("pdf_binding_status") == "unique_widget_path_candidate"
        and len(native_names) == 1
        and len(widgets) == 1
        and str(widgets[0].get("field_type", "")).casefold() == "text"
        and field.get("access") not in {"readOnly", "protected"}
    )


def _native_xfa_value_max_length(field: Mapping[str, Any]) -> int | None:
    lengths = [int(widget["max_length"]) for widget in field.get("widgets", [])
               if widget.get("max_length") is not None]
    if field.get("max_length") is not None:
        lengths.append(int(field["max_length"]))
    picture = field.get("format_picture")
    match = re.fullmatch(r"text\{(9{2,32})\}", picture or "")
    if match:
        lengths.append(len(match.group(1)))
    return min(lengths) if lengths else None


def _validate_native_xfa_value_format(field: Mapping[str, Any], value: str) -> str:
    """Enforce exact digit masks declared by XFA for identifier fields."""
    picture = field.get("format_picture")
    match = re.fullmatch(r"text\{([9 ]{2,63})\}", picture or "")
    digit_count = len(match.group(1).replace(" ", "")) if match else 0
    if digit_count >= 2 and not re.fullmatch(rf"\d{{{digit_count}}}", value):
        raise ValueError(
            f"{field['candidate_id']}: value must contain exactly {digit_count} digits"
        )
    return value


def read_intake_xfa_fields(pdf_path: Path | str, database_path: Path | str, template_sha256: str,
                           candidate_ids: Sequence[str] | None = None) -> dict[str, Any]:
    """Read XFA dataset leaves through hash-pinned generic candidates."""
    document, fields = _source_xfa_candidates(database_path, template_sha256, candidate_ids)
    input_sha, values, path_errors = _read_xfa_candidates(pdf_path, document, fields)
    _, _, native_fields = _pdf_fields(pdf_path, allow_xfa=True)
    result_fields = []
    issues = []
    for field in fields:
        dataset_path = field["dataset_path_candidate"]
        value_source_method = None
        invalid_native_format = False
        native_fallback = _native_xfa_value_fallback_candidate(field)
        native_field_name = (
            field["pdf_field_candidates"][0]
            if field["path_status"] == "native_candidate" or native_fallback else None
        )
        if native_field_name is not None:
            try:
                _validate_widget_geometry(pdf_path, [{"source_ref": native_field_name,
                                                       "widgets": field["widgets"]}])
                native = native_fields.get(native_field_name)
                if native is None or str(native.get("/FT")) not in {"/Tx", "/Ch"}:
                    raise ValueError("native-only XFA candidate is not a text or choice PDF field")
                raw_value = native.get("/V")
                value = None if raw_value is None else str(raw_value)
                if value and native_fallback:
                    try:
                        value = _validate_native_xfa_value_format(field, value)
                    except ValueError as exc:
                        eligible = False
                        invalid_native_format = True
                        native_error = str(exc)
                    else:
                        eligible = True
                else:
                    eligible = True
            except ValueError as exc:
                value = None
                eligible = False
                native_error = str(exc)
        else:
            eligible = (field["path_status"] in {
                "candidate", "shared_candidate", "shared_readonly_candidate", "choice_candidate",
                "choice_list_candidate", "shared_protected_mirror",
            }
                        and dataset_path not in path_errors)
            value = values.get(dataset_path) if eligible else None
            native_error = None
        invalid_xfa_date = False
        if eligible and value is not None and field["value_type_candidate"] == "date":
            try:
                value = _normalize_xfa_date_value(field, value)
            except ValueError as exc:
                eligible = False
                invalid_xfa_date = True
                native_error = str(exc)
        invalid_choice_state = (
            eligible and field["path_status"] == "choice_candidate" and value is not None
            and value not in {state["value"] for state in field["control_states"]}
        )
        invalid_choice_list_value = (
            eligible and (field["path_status"] == "choice_list_candidate"
                          or (field["path_status"] in {"shared_candidate", "shared_protected_mirror"}
                              and field["input_type"] == "enum")) and value is not None
            and value not in {option["option_value"] for option in field["options"]}
        )
        if invalid_choice_state or invalid_choice_list_value:
            eligible = False
        state_options = ([{
            "value": option["option_value"], "label": option["option_label"],
            "mapping_status": option["mapping_status"],
            "extraction_method": option["extraction_method"],
            "pdf_option_export": option["option_value"],
        } for option in field["options"]] if field["path_status"] == "choice_list_candidate"
            or (field["path_status"] in {"shared_candidate", "shared_protected_mirror"}
                and field["input_type"] == "enum")
            else [{key: state[key] for key in ("value", "label", "mapping_status", "extraction_method")
                   if key in state} for state in field["control_states"]])
        if eligible:
            value_source_method = ("native_pdf_value_v1" if native_field_name is not None
                                   else "xfa_dataset_value_v1")
        else:
            native_checkbox = _native_xfa_checkbox_read(pdf_path, field, native_fields)
            if native_checkbox is not None:
                value, state_options = native_checkbox
                eligible = True
                value_source_method = "native_xfa_checkbox_appearance_v1"
            elif field["path_status"] == "native_radio_option_candidate":
                radio = _native_xfa_radio_option_mapping(pdf_path, field, native_fields)
                native = native_fields.get(radio["native_name"]) if radio else None
                if radio and native is not None:
                    raw_value = native.get("/V")
                    raw_value = None if raw_value is None else str(raw_value)
                    kids = native.indirect_reference.get_object().get("/Kids") or []
                    appearances = [str(kid.get_object().get("/AS") or "/Off") for kid in kids]
                    expected = [
                        radio["on_states"][index]
                        if raw_value == radio["on_states"][index] else "/Off"
                        for index in range(len(kids))
                    ]
                    if raw_value in {None, "/Off"} and appearances == ["/Off"] * len(kids):
                        value = None
                        eligible = True
                    elif raw_value in radio["on_states"] and appearances == expected:
                        value = ("true" if radio["on_states"].index(raw_value)
                                 == radio["option_index"] else "false")
                        eligible = True
                    if eligible:
                        state_options = [{
                            "value": field["control_states"][0]["value"],
                            "label": field["control_states"][0].get("label"),
                            "mapping_status": "matched_native_radio_option",
                            "extraction_method": "xfa-native-radio-option-v1",
                        }]
                        value_source_method = "native_xfa_radio_group_value_v1"
        status = ("present" if value else "blank") if eligible else "unsupported"
        if not eligible:
            code = ("INVALID_XFA_DATASET_PATH" if dataset_path in path_errors else
                    "INVALID_XFA_DATE" if invalid_xfa_date else
                    "INVALID_NATIVE_XFA_FORMAT" if invalid_native_format else
                    "UNSUPPORTED_NATIVE_ONLY_BINDING" if native_field_name is not None else
                    "UNSUPPORTED_SHARED_XFA_PATH" if field["path_status"] == "duplicate_candidate" else
                    "INVALID_XFA_CHOICE_STATE" if invalid_choice_state else
                    "INVALID_XFA_CHOICE_LIST_VALUE" if invalid_choice_list_value else
                    "UNSUPPORTED_XFA_BINDING")
            message = (f"dataset path {dataset_path!r} is shared by multiple template fields "
                       "whose mirror bindings could not be proven safe"
                       if field["path_status"] == "duplicate_candidate" else
                       native_error or path_errors.get(dataset_path,
                           "XFA data value is not among extracted raw choice states" if invalid_choice_state else
                           "XFA dataset value is not among extracted choice-list options"
                           if invalid_choice_list_value else
                           "no unique writable dataset path or supported control evidence"))
            issues.append({"candidate_id": field["candidate_id"], "code": code,
                           "message": message})
        result_fields.append({
            "candidate_id": field["candidate_id"], "source_ref": field["source_ref"],
            "dataset_path_candidate": field["dataset_path_candidate"],
            "value_type_candidate": field["value_type_candidate"],
            "value_type_method": field["value_type_method"],
            "printed_identifier_candidate": field["printed_identifier"],
            "printed_reference_candidates": field["printed_reference_candidates"],
            "printed_option_identifier_candidate": field["printed_option_identifier"],
            "identifier_kind_candidate": field["identifier_kind"],
            "occurrence_candidate": field["occurrence_candidate"],
            "description_candidate": field["description_candidate"], "language": field["language"],
            "localization_language_method": field["localization_language_method"],
            "candidate_role": field["candidate_role"],
            "candidate_role_method": field["candidate_role_method"],
            "fill_instruction_candidate": field["fill_instruction_candidate"],
            "native_pdf_field_candidates": field["pdf_field_candidates"],
            "binding_status_candidate": (
                "native_candidate" if eligible and native_fallback else field["path_status"]
            ),
            "state_options": state_options,
            "rendered_geometry_candidates": field["rendered_geometry_candidates"],
            "value_source_method": value_source_method,
            "value": value, "value_status": status, "mapping_review_status": field["review_status"],
            "evidence": field["widgets"],
        })
    return {"contract_version": "1", "operation": "read_intake_xfa_fields",
            "status": "partial" if issues else "complete",
            "document": {"template_sha256": template_sha256, "input_sha256": input_sha,
                         "page_count": document["page_count"]},
            "fields": result_fields, "semantic_mapping_status": "review_required",
            "tax_validation_status": "not_implemented", "issues": issues}


def _intake_adapter(database_path: Path | str, template_sha256: str,
                    candidate_ids: Sequence[str] | None = None) -> str:
    """Resolve one generic adapter from stored PDF capabilities or candidate IDs."""
    with sqlite3.connect(database_path) as db:
        db.row_factory = sqlite3.Row
        if candidate_ids is None:
            document = db.execute(
                "SELECT has_xfa,widget_count FROM intake_documents WHERE sha256=?",
                (template_sha256,),
            ).fetchone()
            if document is None:
                raise ValueError("template hash is not present in the generic intake database")
            if document["has_xfa"]:
                return "xfa"
            if document["widget_count"]:
                return "acroform"
            try:
                static = db.execute(
                    "SELECT 1 FROM static_layout_runs WHERE source_sha256=? AND extractor_version=?",
                    (template_sha256, STATIC_LAYOUT_VERSION),
                ).fetchone()
            except sqlite3.OperationalError:
                static = None
            if static:
                return "cells"
            raise ValueError("intake has no XFA, native widgets, or current static-layout adapter")

        if not candidate_ids or any(not isinstance(item, str) or not item for item in candidate_ids):
            raise ValueError("candidate_ids must be a non-empty list of strings")
        if len(set(candidate_ids)) != len(candidate_ids):
            raise ValueError("candidate_ids must not contain duplicates")
        adapters: set[str] = set()
        for candidate_id in candidate_ids:
            candidate_rows = db.execute(
                "SELECT source_kind FROM intake_field_candidates WHERE sha256=? AND candidate_id=?",
                (template_sha256, candidate_id),
            ).fetchall()
            matches = [{"xfa": "xfa", "acroform": "acroform"}[row["source_kind"]]
                       for row in candidate_rows if row["source_kind"] in {"xfa", "acroform"}]
            try:
                static_row = db.execute(
                    "SELECT 1 FROM static_layout_candidates WHERE source_sha256=? "
                    "AND extractor_version=? AND candidate_id=?",
                    (template_sha256, STATIC_LAYOUT_VERSION, candidate_id),
                ).fetchone()
            except sqlite3.OperationalError:
                static_row = None
            if static_row:
                matches.append("cells")
            if len(matches) != 1:
                raise ValueError(f"candidate {candidate_id!r} is missing or ambiguous in generic intake")
            adapters.add(matches[0])
        if len(adapters) != 1:
            raise ValueError("one operation cannot mix candidate IDs from multiple PDF adapters")
        return next(iter(adapters))


def resolve_intake_template_sha256(
    pdf_path: Path | str, database_path: Path | str,
    template_sha256: str | None = None,
) -> str:
    """Resolve an intake template by exact PDF hash or a unique XFA template packet."""
    if template_sha256 is not None:
        return template_sha256

    source = Path(pdf_path)
    input_sha256 = hashlib.sha256(source.read_bytes()).hexdigest()
    with sqlite3.connect(database_path) as db:
        exact = db.execute(
            "SELECT sha256 FROM intake_documents WHERE sha256=?", (input_sha256,),
        ).fetchone()
        if exact is not None:
            return exact[0]

    reader = PdfReader(source, strict=True)
    try:
        fingerprint = _xfa_template_fingerprint(reader)
    except ValueError:
        fingerprint = None

    if fingerprint is not None:
        with sqlite3.connect(database_path) as db:
            columns = {row[1] for row in db.execute("PRAGMA table_info(intake_documents)")}
            if "xfa_template_sha256" not in columns:
                db.execute("ALTER TABLE intake_documents ADD COLUMN xfa_template_sha256 TEXT")
            matches = [row[0] for row in db.execute(
                "SELECT sha256 FROM intake_documents "
                "WHERE has_xfa=1 AND xfa_template_sha256=? ORDER BY sha256",
                (fingerprint,),
            )]
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            raise ValueError(
                "input PDF's XFA template fingerprint matches multiple intake templates; "
                "supply --template-sha256 to select one"
            )
        raise ValueError("no generic intake template matches the input PDF's XFA template fingerprint")

    structure_fingerprint = acroform_structure_sha256(source)
    if structure_fingerprint is not None:
        with sqlite3.connect(database_path) as db:
            columns = {row[1] for row in db.execute("PRAGMA table_info(intake_documents)")}
            if "acroform_structure_sha256" not in columns:
                db.execute("ALTER TABLE intake_documents ADD COLUMN acroform_structure_sha256 TEXT")
            matches = [row[0] for row in db.execute(
                "SELECT sha256 FROM intake_documents "
                "WHERE has_xfa=0 AND acroform_structure_sha256=? ORDER BY sha256",
                (structure_fingerprint,),
            )]
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            raise ValueError(
                "input PDF's AcroForm structure matches multiple intake templates; "
                "supply --template-sha256 to select one"
            )
    static_fingerprint = static_layout_structure_sha256(source.read_bytes())
    if static_fingerprint is not None:
        with sqlite3.connect(database_path) as db:
            columns = {row[1] for row in db.execute("PRAGMA table_info(intake_documents)")}
            if "static_layout_structure_sha256" not in columns:
                db.execute("ALTER TABLE intake_documents ADD COLUMN static_layout_structure_sha256 TEXT")
            matches = [row[0] for row in db.execute(
                "SELECT sha256 FROM intake_documents "
                "WHERE static_layout_structure_sha256=? ORDER BY sha256",
                (static_fingerprint,),
            )]
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            raise ValueError(
                "input PDF's static layout matches multiple intake templates; "
                "supply --template-sha256 to select one"
            )
    raise ValueError(
        "input PDF hash and form structure do not match a generic intake template; "
        "supply --template-sha256"
    )


def read_intake_document(pdf_path: Path | str, database_path: Path | str,
                         template_sha256: str | None = None,
                         candidate_ids: Sequence[str] | None = None, *, ocr: bool = False,
                         ocr_language: str = "eng+fra") -> dict[str, Any]:
    """Read via a pinned adapter, resolving exact hashes or a unique XFA template."""
    template_sha256 = resolve_intake_template_sha256(
        pdf_path, database_path, template_sha256,
    )
    adapter = _intake_adapter(database_path, template_sha256, candidate_ids)
    if adapter == "xfa":
        return read_intake_xfa_fields(pdf_path, database_path, template_sha256, candidate_ids)
    if adapter == "acroform":
        return read_intake_fields(pdf_path, database_path, template_sha256, candidate_ids)
    return read_intake_cells(
        pdf_path, database_path, template_sha256, candidate_ids,
        ocr=ocr, ocr_language=ocr_language,
    )


def fill_intake_document(pdf_path: Path | str, database_path: Path | str, template_sha256: str,
                         values: Mapping[str, Any], output_path: Path | str) -> dict[str, Any]:
    """Fill selected generic candidates through their hash-pinned PDF adapter."""
    if not isinstance(values, Mapping) or not values:
        raise ValueError("values must be a non-empty object keyed by intake candidate ID")
    adapter = _intake_adapter(database_path, template_sha256, list(values))
    if adapter == "xfa":
        return fill_intake_xfa_fields(pdf_path, database_path, template_sha256, values, output_path)
    if adapter == "acroform":
        return fill_intake_fields(pdf_path, database_path, template_sha256, values, output_path)
    return fill_intake_cells(pdf_path, database_path, template_sha256, values, output_path)


def fill_intake_xfa_fields(pdf_path: Path | str, database_path: Path | str, template_sha256: str,
                           values: Mapping[str, Any], output_path: Path | str) -> dict[str, Any]:
    """Fill selected, uniquely proposed XFA dataset paths by candidate ID, then read back."""
    if not isinstance(values, Mapping) or not values:
        raise ValueError("values must be a non-empty object keyed by XFA candidate ID")
    candidate_ids = list(values)
    document, fields = _source_xfa_candidates(database_path, template_sha256, candidate_ids)
    source, output = Path(pdf_path), Path(output_path)
    signature_policy, signature_evidence = ensure_unsigned_pdf(source)
    if source.resolve() == output.resolve():
        raise ValueError("output PDF must not overwrite the input")
    if output.exists():
        raise ValueError("output PDF already exists; choose a new path")
    input_sha = hashlib.sha256(source.read_bytes()).hexdigest()
    if input_sha != template_sha256:
        raise ValueError("fill input must match the exact hash-pinned blank template")
    field_by_id = {field["candidate_id"]: field for field in fields}
    dataset_values = {}
    native_pdf_field_names: dict[str, str] = {}
    shared_native_field_names: dict[str, list[str]] = {}
    shared_dataset_field_names: dict[str, list[str]] = {}
    native_only_field_names: dict[str, str] = {}
    native_checkbox_expected: dict[str, str] = {}
    native_radio_field_names: dict[str, str] = {}
    native_radio_groups: dict[str, dict[str, Any]] = {}
    native_radio_constraints: dict[str, dict[str, Any]] = {}
    acroform_values: dict[str, str] = {}
    checkbox_states: dict[str, dict[str, str]] = {}
    pdf_checkbox_groups: dict[str, list[dict[str, str]]] = {}
    handled_checkbox_groups: set[str] = set()
    all_xfa_fields: list[dict[str, Any]] | None = None
    source_read = read_intake_xfa_fields(source, database_path, template_sha256, candidate_ids)
    source_values = {field["candidate_id"]: field for field in source_read["fields"]}
    _, _, source_native_fields = _pdf_fields(source, allow_xfa=True)
    if any(field_by_id[candidate_id]["path_status"] == "duplicate_candidate"
           and field_by_id[candidate_id]["control_type"] == "checkButton"
           for candidate_id in candidate_ids):
        _, all_xfa_fields = _source_xfa_candidates(database_path, template_sha256)
        for candidate_id in candidate_ids:
            field = field_by_id[candidate_id]
            if field["path_status"] != "duplicate_candidate" or field["control_type"] != "checkButton":
                continue
            path = field["dataset_path_candidate"]
            if path not in pdf_checkbox_groups:
                group = _xfa_shared_checkbox_group(source, all_xfa_fields, path)
                if group is not None:
                    pdf_checkbox_groups[path] = group
    for candidate_id, value in values.items():
        field = field_by_id[candidate_id]
        group_path = field["dataset_path_candidate"]
        is_group_checkbox = group_path in pdf_checkbox_groups
        native_fallback = _native_xfa_value_fallback_candidate(field)
        native_source_read = (
            source_values[candidate_id]["value_status"] in {"blank", "present"}
            and source_values[candidate_id]["value_source_method"] == "native_pdf_value_v1"
        )
        if (source_values[candidate_id]["value_status"] == "unsupported" and not is_group_checkbox
                and field["path_status"] != "native_radio_option_candidate"
                and not (native_fallback and native_source_read)):
            issue = next((item for item in source_read["issues"]
                          if item["candidate_id"] == candidate_id), None)
            raise ValueError(f"{candidate_id}: {issue['message'] if issue else 'selected PDF binding is unsupported'}")
        if field["path_status"] == "shared_readonly_candidate":
            raise ValueError(
                f"{candidate_id}: shared XFA dataset path includes a protected mirror field; "
                "automatic PDF filling is blocked until its output behavior is verified"
            )
        if field["path_status"] == "shared_protected_mirror":
            raise ValueError(
                f"{candidate_id}: this control is a protected mirror; fill its writable shared-path candidate"
            )
        value_type = field["value_type_candidate"]
        if field["path_status"] == "native_radio_option_candidate":
            radio = _native_xfa_radio_option_mapping(source, field, source_native_fields)
            if radio is None:
                raise ValueError(f"{candidate_id}: native radio option mapping is not uniquely verified")
            if not isinstance(value, str) or value not in {"true", "false"}:
                raise ValueError(f"{candidate_id}: native radio option value must be 'true' or 'false'")
            group = native_radio_constraints.setdefault(
                radio["native_name"],
                {"widget_on_states": radio["on_states"], "requested_options": {}},
            )
            if group["widget_on_states"] != radio["on_states"]:
                raise ValueError(f"inconsistent native radio options for {radio['native_name']!r}")
            option_index = radio["option_index"]
            requested_options = group["requested_options"]
            selected_value = value == "true"
            if (option_index in requested_options
                    and requested_options[option_index] != selected_value):
                raise ValueError(
                    f"conflicting Boolean values supplied for native radio group {radio['native_name']!r}"
                )
            requested_options[option_index] = selected_value
            native_radio_field_names[candidate_id] = radio["native_name"]
            continue
        if is_group_checkbox:
            if group_path in handled_checkbox_groups:
                raise ValueError(f"{candidate_id}: supply only one candidate for a shared checkbox group")
            native_name = (field["pdf_field_candidates"][0]
                           if len(field["pdf_field_candidates"]) == 1 else None)
            mapping = next((item for item in pdf_checkbox_groups[group_path]
                            if item["pdf_field_name"] == native_name), None)
            if (value_type != "boolean" or not isinstance(value, str) or mapping is None
                    or mapping.get("ambiguous_option_state") == "true"
                    or value not in {mapping["xfa_on"], mapping["xfa_off"]}):
                raise ValueError(
                    f"{candidate_id}: shared checkbox state is ambiguous or outside the verified states"
                )
            dataset_values[group_path] = value
            handled_checkbox_groups.add(group_path)
            continue
        if field["path_status"] == "native_candidate" or (native_fallback and native_source_read):
            if value_type not in {"text", "decimal", "integer", "percentage", "identifier", "date"}:
                raise ValueError(f"{candidate_id}: unsupported native-only candidate type {value_type!r}")
            if field["pdf_binding_status"] != "unique_widget_path_candidate" \
                    or len(field["pdf_field_candidates"]) != 1:
                raise ValueError(f"{candidate_id}: native-only PDF field binding is not unique")
            native_name = field["pdf_field_candidates"][0]
            if native_fallback:
                native_field = source_native_fields.get(native_name)
                if native_field is None or str(native_field.get("/FT")) != "/Tx":
                    raise ValueError(f"{candidate_id}: native-only PDF field is not a text field")
                if int(native_field.get("/Ff", 0)) & 1:
                    raise ValueError(f"{candidate_id}: native-only PDF field is read-only")
                _validate_widget_geometry(source, [{"source_ref": native_name,
                                                     "widgets": field["widgets"]}])
            native_value = _validate_value(
                {"candidate_id": candidate_id, "value_type": value_type}, value,
            )
            max_length = (_native_xfa_value_max_length(field) if native_fallback
                          else field.get("max_length"))
            if native_fallback:
                native_value = _validate_native_xfa_value_format(field, native_value)
            acroform_values[native_name] = _validate_max_length(
                candidate_id, native_value, max_length,
            )
            native_only_field_names[candidate_id] = native_name
            continue
        if field["path_status"] == "native_checkbox_candidate":
            _, _, source_native_fields = _pdf_fields(source, allow_xfa=True)
            mapping = _native_xfa_checkbox_read(source, field, source_native_fields)
            if mapping is None:
                raise ValueError(f"{candidate_id}: native checkbox state is not uniquely verified")
            selected_state = [state for state in mapping[1]
                              if state["value"] == value and state["pdf_option_export"] is not None]
            if len(selected_state) != 1:
                raise ValueError(f"{candidate_id}: value must match a native checkbox state")
            native_name = field["pdf_field_candidates"][0]
            native_only_field_names[candidate_id] = native_name
            native_checkbox_expected[candidate_id] = selected_state[0]["pdf_option_export"]
            acroform_values[native_name] = selected_state[0]["pdf_option_export"]
            continue
        if field["path_status"] not in {
            "candidate", "shared_candidate", "choice_candidate", "choice_list_candidate",
        }:
            raise ValueError(f"{candidate_id}: XFA dataset binding candidate is unsupported")
        if field["path_status"] == "choice_candidate":
            allowed_states = {state["value"] for state in field["control_states"]}
            if not isinstance(value, str) or value not in allowed_states:
                raise ValueError(f"{candidate_id}: value must match one of the extracted XFA choice states")
            path = field["dataset_path_candidate"]
            if path in dataset_values and dataset_values[path] != value:
                raise ValueError(f"conflicting values supplied for shared XFA dataset path {path!r}")
            dataset_values[path] = value
        elif (field["path_status"] == "choice_list_candidate"
              or (field["path_status"] == "shared_candidate" and field["input_type"] == "enum")):
            allowed_values = {option["option_value"] for option in field["options"]}
            if not isinstance(value, str) or value not in allowed_values:
                raise ValueError(f"{candidate_id}: value must match one of the extracted XFA choice-list options")
            path = field["dataset_path_candidate"]
            if path in dataset_values and dataset_values[path] != value:
                raise ValueError(f"conflicting values supplied for shared XFA dataset path {path!r}")
            dataset_values[path] = value
            if field["path_status"] == "choice_list_candidate":
                native_pdf_field_names[path] = field["native_choice_pdf_field"]
        else:
            if value_type not in {"text", "decimal", "integer", "identifier", "date", "year"}:
                raise ValueError(f"{candidate_id}: unsupported XFA candidate value type {value_type!r}")
            path = field["dataset_path_candidate"]
            validated_value = _validate_value(
                {"candidate_id": candidate_id, "value_type": value_type}, value,
            )
            validated_value = _validate_max_length(
                candidate_id, validated_value, field.get("max_length"),
            )
            if value_type == "identifier":
                validated_value = _validate_native_xfa_value_format(field, validated_value)
            if value_type == "date":
                validated_value = _xfa_date_storage_value(field, validated_value)
            if path in dataset_values and dataset_values[path] != validated_value:
                raise ValueError(f"conflicting values supplied for shared XFA dataset path {path!r}")
            dataset_values[path] = validated_value
        if (field["path_status"] == "shared_candidate"):
            if all_xfa_fields is None:
                _, all_xfa_fields = _source_xfa_candidates(database_path, template_sha256)
            mirror_fields = [candidate for candidate in all_xfa_fields
                             if candidate["dataset_path_candidate"] == field["dataset_path_candidate"]
                             and candidate["path_status"] in {
                                 "shared_candidate", "shared_protected_mirror",
                             }]
            mirror_names = sorted({name for candidate in mirror_fields
                                   for name in candidate["pdf_field_candidates"]})
            if not mirror_names:
                raise ValueError(f"{candidate_id}: shared XFA path has no verified mirror fields")
            writable_names = sorted({name for candidate in mirror_fields
                                     if candidate["access"] not in {"readOnly", "protected"}
                                     for name in candidate["pdf_field_candidates"]})
            if not writable_names:
                raise ValueError(f"{candidate_id}: shared XFA path has no writable PDF field")
            shared_native_field_names[field["dataset_path_candidate"]] = writable_names
            shared_dataset_field_names[field["dataset_path_candidate"]] = mirror_names
            native_pdf_field_names.setdefault(field["dataset_path_candidate"],
                                               field["pdf_field_candidates"][0])
            # Protected mirrors are never accepted as independent request
            # targets, but their native values must follow the writable shared
            # dataset so PDF viewers that render AcroForm widgets show them.
            for name in mirror_names:
                acroform_values[name] = dataset_values[field["dataset_path_candidate"]]
        elif (field["path_status"] == "candidate"
                and field["input_type"] in {"text", "decimal", "integer", "date"}
                and field["pdf_binding_status"] == "unique_widget_path_candidate"
                and len(field["pdf_field_candidates"]) == 1):
            native_pdf_field_names[field["dataset_path_candidate"]] = field["pdf_field_candidates"][0]
        elif field["path_status"] == "choice_candidate":
            radio_mapping = _xfa_radio_pdf_mapping(source, field)
            if radio_mapping is not None:
                native_name, state_mapping = radio_mapping
                native_pdf_field_names[field["dataset_path_candidate"]] = native_name
                checkbox_states[field["dataset_path_candidate"]] = state_mapping
    for native_name, group in native_radio_constraints.items():
        possible = set(range(len(group["widget_on_states"])))
        for option_index, is_selected in group["requested_options"].items():
            if is_selected:
                possible.intersection_update({option_index})
            else:
                possible.discard(option_index)
        if len(possible) != 1:
            if not possible:
                raise ValueError(
                    f"conflicting Boolean values supplied for native radio group {native_name!r}"
                )
            raise ValueError(
                f"Boolean values do not identify exactly one selected option for "
                f"native radio group {native_name!r}"
            )
        native_radio_groups[native_name] = {
            "selected_index": next(iter(possible)),
            "widget_on_states": group["widget_on_states"],
        }
    try:
        fill_xfa_values(source, output, dataset_values, pdf_field_names=native_pdf_field_names,
                        pdf_checkbox_states=checkbox_states, pdf_checkbox_groups=pdf_checkbox_groups,
                        acroform_values=acroform_values,
                        acroform_radio_groups=native_radio_groups)
        readback = read_intake_xfa_fields(output, database_path, template_sha256, candidate_ids)
        observed = {field["candidate_id"]: field["value"] for field in readback["fields"]}
        mismatch = [candidate_id for candidate_id, value in values.items()
                    if observed.get(candidate_id) != value]
        if mismatch:
            raise ValueError("written XFA values did not read back exactly: " + ", ".join(mismatch))
        native_values = PdfReader(output, strict=True).get_fields() or {}
        for field_name, group in native_radio_groups.items():
            native = native_values.get(field_name)
            native_value = None if native is None or native.get("/V") is None else str(native.get("/V"))
            expected = group["widget_on_states"][group["selected_index"]]
            if native_value != expected:
                raise ValueError(f"native PDF radio group {field_name!r} failed exact value readback")
        for dataset_path in handled_checkbox_groups:
            selected_value = dataset_values[dataset_path]
            for widget in pdf_checkbox_groups[dataset_path]:
                native = native_values.get(widget["pdf_field_name"])
                observed_native = None if native is None or native.get("/V") is None else str(native.get("/V"))
                expected_native = (widget["pdf_on"] if selected_value == widget["option_value"]
                                   else widget["pdf_off"])
                if observed_native != expected_native:
                    raise ValueError(
                        f"shared checkbox PDF field {widget['pdf_field_name']!r} failed exact value readback"
                    )
        native_readbacks: dict[str, str | None] = {}
        for candidate_id, field_name in native_radio_field_names.items():
            native = native_values.get(field_name)
            native_readbacks[candidate_id] = (
                None if native is None or native.get("/V") is None else str(native.get("/V"))
            )
        for dataset_path, names in shared_dataset_field_names.items():
            for field_name in names:
                native = native_values.get(field_name)
                native_value = None if native is None or native.get("/V") is None else str(native.get("/V"))
                if native_value != dataset_values[dataset_path]:
                    raise ValueError(f"shared native PDF mirror {field_name!r} failed exact value readback")
        for candidate_id in candidate_ids:
            if candidate_id in native_only_field_names:
                field_name = native_only_field_names[candidate_id]
                native = native_values.get(field_name)
                native_value = None if native is None or native.get("/V") is None else str(native.get("/V"))
                expected_native = native_checkbox_expected.get(candidate_id, values[candidate_id])
                if native_value != expected_native:
                    raise ValueError(f"native-only PDF field {field_name!r} failed exact value readback")
                native_readbacks[candidate_id] = native_value
                continue
            field = field_by_id[candidate_id]
            dataset_path = field["dataset_path_candidate"]
            if dataset_path in native_pdf_field_names:
                field_name = (field["pdf_field_candidates"][0]
                              if field["path_status"] == "shared_candidate"
                              else native_pdf_field_names[dataset_path])
                native = native_values.get(field_name)
                native_value = None if native is None or native.get("/V") is None else str(native.get("/V"))
                expected_native_value = dataset_values[dataset_path]
                state_mapping = checkbox_states.get(dataset_path)
                if state_mapping:
                    expected_native_value = (state_mapping["pdf_on"]
                                             if values[candidate_id] == state_mapping["xfa_on"]
                                             else state_mapping["pdf_off"])
                if native_value != expected_native_value:
                    raise ValueError(f"native PDF field {field_name!r} failed exact value readback")
                native_readbacks[candidate_id] = native_value
    except Exception:
        output.unlink(missing_ok=True)
        raise
    return {"contract_version": "1", "operation": "fill_intake_xfa_fields", "status": "complete",
            "document": {"template_sha256": template_sha256, "input_sha256": input_sha,
                         "output_sha256": readback["document"]["input_sha256"], "output_path": str(output),
                         "signature_policy": signature_policy,
                         "signature_evidence": signature_evidence},
            "written": [{"candidate_id": field["candidate_id"],
                         "dataset_path_candidate": field["dataset_path_candidate"],
                         "printed_identifier_candidate": field["printed_identifier"],
                         "printed_reference_candidates": field["printed_reference_candidates"],
                         "printed_option_identifier_candidate": field["printed_option_identifier"],
                         "identifier_kind_candidate": field["identifier_kind"],
                         "occurrence_candidate": field["occurrence_candidate"],
                         "description_candidate": field["description_candidate"],
                         "localization_language_method": field["localization_language_method"],
                         "candidate_role": field["candidate_role"],
                         "candidate_role_method": field["candidate_role_method"],
                         "fill_instruction_candidate": field["fill_instruction_candidate"],
                         "value": values[field["candidate_id"]],
                         "readback_value": observed[field["candidate_id"]],
                         "native_pdf_field_name": native_only_field_names.get(field["candidate_id"])
                         or native_radio_field_names.get(field["candidate_id"])
                         or (field["pdf_field_candidates"][0]
                             if field["path_status"] in {"shared_candidate", "shared_protected_mirror"}
                             and field["pdf_field_candidates"] else None)
                         or native_pdf_field_names.get(field["dataset_path_candidate"]),
                         "native_pdf_field_mirror_names": shared_native_field_names.get(
                             field["dataset_path_candidate"], []
                         ),
                         "shared_dataset_pdf_field_names": shared_dataset_field_names.get(
                             field["dataset_path_candidate"], []
                         ),
                         "native_pdf_field_readback": native_readbacks.get(field["candidate_id"]),
                         "evidence": field["widgets"],
                         "mapping_review_status": field["review_status"]} for field in fields],
            "semantic_mapping_status": "review_required", "tax_validation_status": "not_implemented",
            "appearance_status": "not_independently_verified", "issues": []}
