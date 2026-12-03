"""Catalog-backed read/fill operations for explicitly selected XFA editions."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import tempfile
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Mapping, Sequence

from pypdf import PdfReader

from .catalog import _artifact_coverage, _field_accounting_reason, _protected_slip_copy_aliases
from .ingest import _xfa_template_sha256
from .pdf_safety import ensure_unsigned_reader
from .geometry import pdf_rect_to_canonical_top_left
from .xfa_runtime import (
    fill_acroform_values,
    fill_xfa_values,
    read_xfa_repeated_values_with_errors,
    read_xfa_values_with_errors,
)


class FillValidationError(ValueError):
    """Fill rejection with machine-readable field-level accounting."""

    def __init__(self, message: str, field_accounting: dict[str, list[str]]) -> None:
        super().__init__(message)
        self.field_accounting = field_accounting


def _edition_artifact(
    database: Path | str,
    form_id: str,
    edition_id: str,
    language: str,
    artifact_sha256: str | None = None,
):
    with sqlite3.connect(database) as db:
        db.row_factory = sqlite3.Row
        row = db.execute(
            "SELECT f.family, a.sha256, a.xfa_template_sha256, a.field_count, a.widget_count, a.has_xfa FROM forms f "
            "JOIN editions e ON e.form_id=f.form_id "
            "JOIN artifacts a ON a.edition_id=e.edition_id "
            "WHERE f.form_id=? AND e.edition_id=? AND a.language=? "
            + ("AND a.sha256=? " if artifact_sha256 else "")
            + "ORDER BY a.sha256",
            (form_id, edition_id, language, artifact_sha256) if artifact_sha256 else (form_id, edition_id, language),
        ).fetchall()
    if not row:
        raise ValueError("catalog has no artifact for the selected form, edition, and language")
    if len(row) > 1:
        raise ValueError("multiple artifacts match; select an artifact SHA-256 explicitly")
    row = row[0]
    if not row["xfa_template_sha256"]:
        raise ValueError("selected artifact has no XFA template fingerprint")
    return dict(row)


def _mapping_sha256(database: Path | str, artifact_sha256: str, edition_id: str,
                    language: str) -> str:
    """Fingerprint the catalog rows that define one artifact's readable/writable mapping."""
    queries = [
        ("semantic_fields", "SELECT * FROM semantic_fields WHERE edition_id=? ORDER BY field_id", (edition_id,)),
        ("field_localizations", "SELECT * FROM field_localizations WHERE sha256=? AND language=? ORDER BY field_id", (artifact_sha256, language)),
        ("field_bindings", "SELECT * FROM field_bindings WHERE sha256=? ORDER BY field_id", (artifact_sha256,)),
        ("field_binding_widgets", "SELECT * FROM field_binding_widgets WHERE sha256=? ORDER BY field_id, widget_index", (artifact_sha256,)),
        ("field_options", "SELECT * FROM field_options WHERE sha256=? ORDER BY template_path, option_index", (artifact_sha256,)),
        ("xfa_fields", "SELECT * FROM xfa_fields WHERE sha256=? ORDER BY template_path", (artifact_sha256,)),
        ("xfa_field_instances", "SELECT * FROM xfa_field_instances WHERE sha256=? ORDER BY template_path, instance_index", (artifact_sha256,)),
        ("widgets", "SELECT * FROM widgets WHERE sha256=? ORDER BY widget_index", (artifact_sha256,)),
        ("pages", "SELECT * FROM pages WHERE sha256=? ORDER BY page_index", (artifact_sha256,)),
    ]
    snapshot: dict[str, dict[str, Any]] = {}
    with sqlite3.connect(database) as db:
        for table, query, parameters in queries:
            cursor = db.execute(query, parameters)
            snapshot[table] = {
                "columns": [column[0] for column in cursor.description or []],
                "rows": [list(row) for row in cursor],
            }
    encoded = json.dumps(snapshot, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _verify_pdf(pdf_path: Path | str, expected_template_hash: str) -> tuple[PdfReader, str]:
    pdf_bytes = Path(pdf_path).read_bytes()
    actual_sha256 = hashlib.sha256(pdf_bytes).hexdigest()
    try:
        reader = PdfReader(pdf_path, strict=True)
        if reader.is_encrypted and not reader.decrypt(""):
            raise ValueError("encrypted PDF cannot be opened with the empty password")
        root = reader.trailer["/Root"].get_object()
        acroform_ref = root.get("/AcroForm")
        acroform = acroform_ref.get_object() if acroform_ref is not None else None
        actual_template_hash = _xfa_template_sha256(acroform)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("PDF could not be inspected") from exc
    if actual_template_hash != expected_template_hash:
        raise ValueError("PDF XFA template fingerprint does not match the selected catalog edition")
    return reader, actual_sha256


def _identify_read_artifact(
    pdf_path: Path | str,
    database: Path | str,
    form_id: str | None = None,
    edition_id: str | None = None,
    language: str | None = None,
    artifact_sha256: str | None = None,
) -> dict[str, Any]:
    """Resolve a read input by its XFA template fingerprint and optional identity hints."""
    try:
        reader = PdfReader(pdf_path, strict=True)
        if reader.is_encrypted and not reader.decrypt(""):
            raise ValueError("encrypted PDF cannot be opened with the empty password")
        root = reader.trailer["/Root"].get_object()
        acroform_ref = root.get("/AcroForm")
        acroform = acroform_ref.get_object() if acroform_ref is not None else None
        fingerprint = _xfa_template_sha256(acroform)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("PDF could not be inspected for catalog identity") from exc
    if not fingerprint:
        raise ValueError("PDF has no XFA template fingerprint for catalog identity resolution")
    clauses = ["a.xfa_template_sha256=?"]
    params: list[Any] = [fingerprint]
    for column, value in (("f.form_id", form_id), ("e.edition_id", edition_id),
                          ("a.language", language), ("a.sha256", artifact_sha256)):
        if value is not None:
            clauses.append(f"{column}=?")
            params.append(value)
    with sqlite3.connect(database) as db:
        db.row_factory = sqlite3.Row
        rows = [dict(row) for row in db.execute(
            "SELECT f.family, f.form_id, e.edition_id, a.language, a.sha256, a.xfa_template_sha256 "
            "FROM artifacts a JOIN editions e USING(edition_id) JOIN forms f USING(form_id) WHERE "
            + " AND ".join(clauses) + " ORDER BY f.form_id, e.edition_id, a.language, a.sha256",
            params,
        )]
    if not rows:
        raise ValueError("no catalogued artifact matches the PDF template fingerprint and supplied identity hints")
    if len(rows) > 1:
        identities = ", ".join(
            f"{row['form_id']}/{row['edition_id']}/{row['language']}/{row['sha256']}" for row in rows
        )
        raise ValueError(f"PDF identity is ambiguous; supply form, edition, language, or artifact hash: {identities}")
    return rows[0]


def _catalog_fields(
    database: Path | str,
    artifact_hash: str,
    language: str,
    artifact_coverage: Mapping[str, Any] | None = None,
) -> tuple[list[dict[str, Any]], list[str], dict[str, list[dict[str, Any]]]]:
    with sqlite3.connect(database) as db:
        db.row_factory = sqlite3.Row
        fields = [dict(row) for row in db.execute(
            "SELECT ? AS language, s.form_id, s.method_version, "
            "COALESCE(s.field_id, x.template_path) AS field_id, x.template_path, "
            "x.field_name, COALESCE(s.value_type, x.input_type) AS input_type, x.input_type AS raw_input_type, "
            "x.control_type, x.format_picture, "
            "COALESCE(s.printed_identifier, x.printed_identifier) AS printed_identifier, "
            "COALESCE(s.identifier_kind, x.identifier_kind) AS identifier_kind, "
            "COALESCE(l.description, x.accessible_label) AS description, "
            "COALESCE(l.filling_instructions, x.fill_instruction_candidate) AS filling_instructions, "
            "x.accessible_label, x.max_length, x.control_states_json, x.access, x.bind_match, "
            "COALESCE(b.dataset_path_candidate, x.dataset_path_candidate) AS dataset_path_candidate, "
            "COALESCE(b.dataset_match_status, x.dataset_match_status) AS dataset_match_status, "
            "b.pdf_field_name_candidate, b.pdf_match_status, "
            "s.occurrence, s.normalization_status, b.binding_status "
            "FROM xfa_fields x LEFT JOIN field_bindings b "
            "ON b.sha256=x.sha256 AND b.template_path=x.template_path "
            "LEFT JOIN semantic_fields s ON s.field_id=b.field_id "
            "LEFT JOIN field_localizations l ON l.field_id=s.field_id AND l.sha256=x.sha256 AND l.language=? "
            "WHERE x.sha256=? ORDER BY x.template_path",
            (language, language, artifact_hash),
        )]
        coverage = artifact_coverage or _artifact_coverage(db, artifact_hash)
        accounted_alias_paths = {
            item["template_path"]
            for item in coverage["accounted_xfa_aliases"]
        }
        fields = [field for field in fields if field["template_path"] not in accounted_alias_paths]
        geometry_by_path: dict[str, list[dict[str, Any]]] = {}
        for geometry in db.execute(
            "SELECT template_path, page_index, x0, y0, x1, y1, page_width_points, page_height_points, "
            "coordinate_space, css_pixels_per_pdf_point, renderer, renderer_version, "
            "pdfjs_field_id, extraction_method FROM xfa_rendered_geometry "
            "WHERE sha256=? ORDER BY template_path, renderer, renderer_version",
            (artifact_hash,),
        ):
            geometry_by_path.setdefault(geometry["template_path"], []).append(dict(geometry))
        for field in fields:
            field["xfa_geometry"] = geometry_by_path.get(field["template_path"], [])
            field["control_states"] = json.loads(field.pop("control_states_json") or "[]")
            field["options"] = [dict(row) for row in db.execute(
                "SELECT option_value, option_label, is_placeholder, is_separator, mapping_status "
                "FROM field_options WHERE sha256=? AND template_path=? ORDER BY option_index",
                (artifact_hash, field["template_path"]),
            )]
            field["pdf_widget_fields"] = [dict(row) for row in db.execute(
                "SELECT w.widget_index, w.field_name, w.appearance_states_json "
                "FROM field_binding_widgets bw JOIN widgets w USING(sha256, widget_index) "
                "WHERE bw.field_id=? AND bw.sha256=? ORDER BY w.widget_index",
                (field["field_id"], artifact_hash),
            )]
            for widget in field["pdf_widget_fields"]:
                widget["appearance_states"] = json.loads(widget.pop("appearance_states_json") or "[]")
            field["xfa_instances"] = [dict(instance) for instance in db.execute(
                "SELECT instance_index, accessible_label, control_states_json "
                "FROM xfa_field_instances WHERE sha256=? AND template_path=? ORDER BY instance_index",
                (artifact_hash, field["template_path"]),
            )]
            for instance in field["xfa_instances"]:
                instance["control_states"] = json.loads(instance.pop("control_states_json") or "[]")
        pdf_names = [row[0] for row in db.execute(
            "SELECT field_name FROM pdf_fields WHERE sha256=? ORDER BY field_name", (artifact_hash,)
        )]
        widgets: dict[str, list[dict[str, Any]]] = {}
        for row in db.execute(
            "SELECT w.widget_index, w.field_name, w.page_index, w.x0, w.y0, w.x1, w.y1, "
            "w.coordinate_space, w.canonical_x0, w.canonical_y0, w.canonical_x1, w.canonical_y1, "
            "p.crop_x0, p.crop_y0, p.crop_x1, p.crop_y1, p.rotation "
            "FROM widgets w JOIN pages p USING(sha256, page_index) "
            "WHERE w.sha256=? ORDER BY w.widget_index",
            (artifact_hash,),
        ):
            widgets.setdefault(row["field_name"], []).append({
                "widget_index": row["widget_index"],
                "page_index": row["page_index"],
                "bbox": [row["x0"], row["y0"], row["x1"], row["y1"]],
                "coordinate_space": row["coordinate_space"],
                "canonical_bbox": (
                    [row["canonical_x0"], row["canonical_y0"], row["canonical_x1"], row["canonical_y1"]]
                    if all(row[key] is not None for key in (
                        "canonical_x0", "canonical_y0", "canonical_x1", "canonical_y1"
                    )) else pdf_rect_to_canonical_top_left(
                    [row["x0"], row["y0"], row["x1"], row["y1"]],
                    [row["crop_x0"], row["crop_y0"], row["crop_x1"], row["crop_y1"]],
                    row["rotation"],
                    )
                ),
                "canonical_coordinate_space": "crop_relative_top_left_display_points",
            })
    widgets_by_index = {
        widget["widget_index"]: widget
        for field_widgets in widgets.values()
        for widget in field_widgets
    }
    for field in fields:
        for widget in field["pdf_widget_fields"]:
            geometry = widgets_by_index.get(widget["widget_index"])
            if geometry is not None:
                widget.update(geometry)
    return fields, pdf_names, widgets


def _excluded_read_controls(
    database: Path | str, artifact_hash: str, fields: Sequence[Mapping[str, Any]]
) -> list[dict[str, str]]:
    """Account for choice-option nodes and known non-value controls separately from data fields."""
    with sqlite3.connect(database) as db:
        grouped_options = {
            row[0]: row[1]
            for row in db.execute(
                "SELECT c.template_path, s.field_id FROM xfa_fields c "
                "JOIN xfa_fields g ON g.sha256=c.sha256 AND g.control_type='exclusiveGroup' "
                "AND substr(c.template_path, 1, length(g.template_path)+1)=g.template_path||'.' "
                "JOIN field_bindings b ON b.sha256=g.sha256 AND b.template_path=g.template_path "
                "JOIN semantic_fields s ON s.field_id=b.field_id "
                "WHERE c.sha256=? AND c.control_type='checkButton' "
                "AND b.binding_status IN ('candidate','candidate_acroform_only',"
                "'candidate_read_only_instruction','candidate_read_only_calculated','candidate_read_only_static')",
                (artifact_hash,),
            )
        }
        # Some PDFs expose an enum as a flat set of AcroForm radio options,
        # with no XFA exclusiveGroup parent. When the mapped enum binds to its
        # first XFA option, account for the remaining sibling option nodes as
        # part of that semantic field instead of returning them as unmapped
        # data fields.
        enum_bindings = db.execute(
            "SELECT b.template_path, s.field_id FROM field_bindings b "
            "JOIN semantic_fields s ON s.field_id=b.field_id "
            "WHERE b.sha256=? AND s.value_type='enum' AND b.binding_status IN "
            "('candidate','candidate_acroform_only','candidate_read_only_instruction',"
            "'candidate_read_only_calculated','candidate_read_only_static')",
            (artifact_hash,),
        ).fetchall()
        for template_path, field_id in enum_bindings:
            if "." not in template_path:
                continue
            prefix = template_path.rsplit(".", 1)[0] + "."
            for row in db.execute(
                "SELECT template_path FROM xfa_fields WHERE sha256=? AND control_type='checkButton' "
                "AND substr(template_path,1,?)=?",
                (artifact_hash, len(prefix), prefix),
            ):
                grouped_options[row[0]] = field_id
    excluded = []
    for field in fields:
        field_id = field["field_id"]
        if field_id in grouped_options:
            excluded.append({
                "field_id": field_id,
                "reason": "choice_option",
                "parent_field_id": grouped_options[field_id],
            })
            continue
        reason = _field_accounting_reason(field.get("field_name"))
        if reason != "semantic_mapping_unreviewed":
            excluded.append({"field_id": field_id, "reason": reason})
    return excluded


def _pdf_name_candidates(field_name: str, pdf_names: Sequence[str]) -> list[str]:
    return [
        name for name in pdf_names
        if name.rsplit(".", 1)[-1].split("[", 1)[0] == field_name
    ]


def _widget_annotation_states(reader: PdfReader) -> dict[str, str | None]:
    """Read widget appearance states by fully qualified PDF field name."""
    states: dict[str, str | None] = {}
    for page in reader.pages:
        for reference in page.get("/Annots", []):
            annotation = reference.get_object()
            if str(annotation.get("/Subtype")) != "/Widget":
                continue
            parts = []
            current = annotation
            while current is not None:
                name = current.get("/T")
                if name is not None:
                    parts.append(str(name))
                parent = current.get("/Parent")
                current = parent.get_object() if parent is not None else None
            if parts:
                states[".".join(reversed(parts))] = (
                    str(annotation.get("/AS")) if annotation.get("/AS") is not None else None
                )
    return states


def _widget_states_by_index(reader: PdfReader) -> dict[int, str | None]:
    """Read widget appearance states in the same page/annotation order used at ingest."""
    states: dict[int, str | None] = {}
    index = 0
    for page in reader.pages:
        for reference in page.get("/Annots", []):
            annotation = reference.get_object()
            if str(annotation.get("/Subtype")) != "/Widget" or annotation.get("/Rect") is None:
                continue
            states[index] = str(annotation.get("/AS")) if annotation.get("/AS") is not None else None
            index += 1
    return states


def _checkbox_state_mapping(field: Mapping[str, Any], pdf_field: Any) -> dict[str, str] | None:
    """Return a verified XFA/AcroForm mapping for a Boolean control."""
    states = field.get("control_states") or []
    if not states or pdf_field is None or str(pdf_field.get("/FT")) != "/Btn":
        return None
    raw_xfa = [state.get("value") for state in states]
    if (any(not isinstance(value, str) or not value for value in raw_xfa)
            or len(raw_xfa) != len(set(raw_xfa))):
        return None
    pdf_states = [str(value) for value in (pdf_field.get("/_States_") or [])]
    if field.get("control_type") == "exclusiveGroup":
        if len(states) != 2:
            return None
        labels = [str(state.get("label", "")).casefold() for state in states]
        options = [str(value).casefold() for value in (pdf_field.get("/Opt") or [])]
        raw_options = [value.casefold() for value in raw_xfa]
        if (
            len(pdf_states) != 2 or len(options) != 2
            or labels not in (["yes", "no"], ["oui", "non"])
            or options != raw_options or len(pdf_field.get("/Kids") or []) != 2
            or "/Off" in pdf_states
        ):
            return None
        return {
            "xfa_on": raw_xfa[0],
            "xfa_off": raw_xfa[1],
            "pdf_on": pdf_states[0],
            "pdf_off": pdf_states[1],
            "widget_kind": "radio_group",
        }
    if field.get("control_type") != "checkButton":
        return None
    on_states = [value for value in pdf_states if value != "/Off"]
    if len(pdf_states) != 2 or len(on_states) != 1 or pdf_states.count("/Off") != 1:
        return None
    if (
        len(states) == 1
        and field.get("pdf_match_status") == "verified_single_checkbox"
        and raw_xfa == ["1"]
        and on_states[0] == "/1"
    ):
        # A one-item XFA checkButton has an implicit unchecked value. This
        # mapping is enabled only when ingestion verifies the exact native
        # widget's /1 and /Off states and records verified_single_checkbox.
        return {
            "xfa_on": "1",
            "xfa_off": "",
            "pdf_on": on_states[0],
            "pdf_off": "/Off",
            "blank_is_off": True,
        }
    # XFA checkButton item order declares on then off. Some CRA checkboxes
    # contain a third raw item; map only the item that matches the native on
    # export and the explicitly declared default as off. Other items stay
    # unmapped and are reported as unsupported on read.
    if on_states[0] != f"/{raw_xfa[0]}":
        return None
    if len(states) == 2:
        xfa_off = raw_xfa[1]
    else:
        defaults = [state.get("value") for state in states if state.get("is_default") is True]
        if len(defaults) != 1 or defaults[0] == raw_xfa[0]:
            return None
        xfa_off = defaults[0]
    return {
        "xfa_on": raw_xfa[0],
        "xfa_off": xfa_off,
        "pdf_on": on_states[0],
        "pdf_off": "/Off",
    }


def _t1135_pure_xfa_checkbox_mapping(field: Mapping[str, Any]) -> dict[str, str] | None:
    """Map only evidenced T1135 one/zero checkbox states with default zero."""
    states = field.get("control_states") or []
    path = field.get("dataset_path_candidate")
    method_version = field.get("method_version")
    path_is_supported = (
        method_version == "t1135-property-type-checkbox-v1"
        and isinstance(path, str)
        and re.fullmatch(r"form1\.Page1\.PartA\.PartA_Checks\.[A-Za-z]+", path)
    ) or (
        method_version == "t1135-amended-return-checkbox-v1"
        and path == "form1.AmendedReturn_CheckBox"
    )
    if (
        field.get("form_id") != "T1135"
        or not path_is_supported
        or field.get("binding_status") != "candidate_pure_xfa"
        or field.get("input_type") != "boolean"
        or field.get("control_type") != "checkButton"
        or [state.get("value") for state in states] != ["1", "0", "2"]
        or sum(state.get("is_default") is True for state in states) != 1
        or not states[1].get("is_default")
    ):
        return None
    return {"xfa_on": "1", "xfa_off": "0"}


def _normalize_percentage(raw_value: str | None) -> str | None:
    """Normalize a displayed percentage to exact percentage points, not a ratio."""
    if raw_value is None:
        return None
    normalized = "".join(raw_value.split())
    if normalized.endswith("%"):
        normalized = normalized[:-1]
    normalized = normalized.replace(",", ".")
    try:
        value = Decimal(normalized)
    except InvalidOperation:
        return None
    return str(value) if value.is_finite() else None


def _percentage_representations_equivalent(
    xfa_value: str | None, pdf_value: str | None
) -> bool:
    """Compare stored XFA ratios with the percentage-point value shown by a PDF widget."""
    if not xfa_value or not pdf_value:
        return False
    xfa_percentage = _normalize_percentage(xfa_value)
    pdf_percentage = _normalize_percentage(pdf_value)
    if xfa_percentage is None or pdf_percentage is None:
        return False
    if xfa_percentage == pdf_percentage:
        return True
    if "%" not in pdf_value:
        return False
    try:
        return Decimal(xfa_value.replace(",", ".")) * 100 == Decimal(pdf_percentage)
    except InvalidOperation:
        return False


def _normalize_integer(raw_value: str | None) -> str | None:
    if raw_value is None:
        return None
    normalized = raw_value.strip()
    return normalized if re.fullmatch(r"[0-9]+", normalized) else None


def _normalize_month_day(raw_value: str | None) -> str | None:
    """Keep a four-digit MMDD value only when it is a valid calendar date component."""
    if raw_value is None or not re.fullmatch(r"[0-9]{4}", raw_value):
        return None
    try:
        date(2000, int(raw_value[:2]), int(raw_value[2:]))
    except ValueError:
        return None
    return raw_value


def _normalize_decimal(
    raw_value: str | None, language: str, *, canonical_xfa: bool = False
) -> str | None:
    """Parse canonical XFA or localized PDF decimals without losing value."""
    if raw_value is None:
        return None
    normalized = raw_value.strip().replace("\u00a0", "").replace("\u202f", "").replace(" ", "")
    if canonical_xfa:
        # XFA datasets store numeric values with invariant decimal points, even
        # when the corresponding AcroForm appearance uses French separators.
        normalized = normalized.replace(",", "")
    elif language == "fr":
        normalized = normalized.replace(".", "").replace(",", ".")
    else:
        normalized = normalized.replace(",", "")
    try:
        value = Decimal(normalized)
    except InvalidOperation:
        return None
    if not value.is_finite():
        return None
    return format(value.normalize(), "f")


def _read_value_rows(
    pdf_path: Path | str,
    reader: PdfReader,
    rows: Sequence[dict[str, Any]],
    pdf_names: Sequence[str],
    widgets_by_name: Mapping[str, list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    dataset_paths = sorted({
        row["dataset_path_candidate"] for row in rows
        if row["dataset_match_status"] == "unique_name_candidate" and row["dataset_path_candidate"]
    })
    dataset_values, dataset_read_failures = (
        read_xfa_values_with_errors(pdf_path, dataset_paths) if dataset_paths else ({}, {})
    )
    repeated_paths = sorted({
        row["dataset_path_candidate"] for row in rows
        if row.get("input_type") == "multi_enum"
        and row.get("pdf_match_status") == "verified_checkbox_group"
        and row.get("dataset_match_status") == "verified_repeated_values"
        and row.get("dataset_path_candidate")
    })
    repeated_dataset_values, repeated_dataset_read_failures = (
        read_xfa_repeated_values_with_errors(pdf_path, repeated_paths) if repeated_paths else ({}, {})
    )
    pdf_values = reader.get_fields() or {}
    widget_states = _widget_annotation_states(reader)
    widget_states_by_index = _widget_states_by_index(reader)
    results = []
    for row in rows:
        result = {key: value for key, value in row.items()
                  if key not in {"dataset_path_candidate", "dataset_match_status", "xfa_geometry"}}
        result["value_type"] = result.get("input_type")
        result["checks"] = []
        result["evidence"] = []
        path = row["dataset_path_candidate"]
        result["dataset_path"] = path
        # A field whose XFA dataset is shared with another semantic field can
        # still be read through its independently verified AcroForm widget.
        # Its fill binding remains blocked because writing the shared dataset
        # value would also change the other field.
        if (
            row["dataset_match_status"] in {
                "explicit_no_bind", "acroform_only_exact_path", "ambiguous_template_instances",
                "ambiguous_name_candidates", "unique_name_candidate", "unmapped",
            }
            and (row.get("bind_match") in {None, "none"}
                 or row["dataset_match_status"] in {
                     "acroform_only_exact_path", "ambiguous_template_instances", "unmapped"
                 })
            and row.get("binding_status") in {
                "candidate_acroform_only", "candidate_read_only_calculated",
                "candidate_read_only_instruction", "candidate_read_only_static",
                "candidate_shared_xfa_alias_unwritable",
            }
            and (row.get("pdf_field_name_candidate") or (
                row.get("input_type") in {"enum", "multi_enum"}
                and row.get("pdf_match_status") == "verified_checkbox_group"
            ))
        ):
            pdf_name = row["pdf_field_name_candidate"]
            field = pdf_values.get(pdf_name)
            if row.get("pdf_match_status") == "verified_single_checkbox":
                widgets = row.get("pdf_widget_fields") or []
                appearances = widgets[0].get("appearance_states") or [] if len(widgets) == 1 else []
                on_states = [state for state in appearances if state != "/Off"]
                widget = widgets[0] if len(widgets) == 1 else None
                raw_state = widget_states_by_index.get(widget["widget_index"]) if widget else None
                valid = (widget is not None and widget.get("field_name") == pdf_name
                         and len(on_states) == 1 and "/Off" in appearances
                         and raw_state in {*on_states, "/Off"})
                value = raw_state == on_states[0] if valid else None
                result.update(
                    value=value, raw_value=raw_state,
                    value_status="present" if valid else "unsupported_state_mapping",
                    method="acroform_only_single_checkbox", pdf_field_name=pdf_name,
                    pdf_field_match_status="verified_single_checkbox",
                    evidence=[{"widget_id": f"widget:{widget['widget_index']}", **widget}] if widget else [],
                )
                results.append(result)
                continue
            if (row.get("input_type") in {"enum", "multi_enum"}
                    and row.get("pdf_match_status") == "verified_checkbox_group"):
                options = [option for option in row.get("options", [])
                           if not option.get("is_placeholder") and not option.get("is_separator")]
                group_widgets = row.get("pdf_widget_fields") or []
                selected = []
                raw_states = []
                valid = bool(group_widgets) and len(group_widgets) == len(options)
                if pdf_name is None:
                    valid = valid and len({widget["field_name"] for widget in group_widgets}) == len(group_widgets)
                for option, widget in zip(options, group_widgets, strict=False):
                    appearance_states = widget.get("appearance_states") or []
                    on_states = [state for state in appearance_states if state != "/Off"]
                    raw_state = widget_states_by_index.get(widget["widget_index"])
                    if len(on_states) != 1 or "/Off" not in appearance_states or raw_state not in {*on_states, "/Off"}:
                        valid = False
                    elif raw_state == on_states[0]:
                        selected.append(option["option_value"])
                    raw_states.append({"widget_index": widget["widget_index"], "state": raw_state})
                if row.get("input_type") == "multi_enum":
                    value = selected if valid else None
                    status = ("present" if valid and selected else "blank" if valid
                              else "unsupported_state_mapping")
                    method = "acroform_only_checkbox_group"
                else:
                    value = selected[0] if valid and len(selected) == 1 else None
                    status = ("present" if value is not None else "blank" if valid and not selected
                              else "conflicting" if valid else "unsupported_state_mapping")
                    method = "acroform_only_button_enum_group"
                result.update(value=value, raw_value=raw_states, value_status=status,
                              method=method, pdf_field_name=pdf_name,
                              pdf_field_names=[widget["field_name"] for widget in group_widgets],
                              pdf_field_match_status="verified_checkbox_group",
                              evidence=[{"widget_id": f"widget:{widget['widget_index']}", **widget}
                                        for widget in group_widgets])
                results.append(result)
                continue
            raw = field.get("/V") if field is not None else None
            raw_value = str(raw) if raw is not None else None
            value = raw_value
            value_status = "present" if value not in (None, "") else "blank"
            if row.get("input_type") == "percentage" and value not in (None, ""):
                value = _normalize_percentage(value)
                value_status = "present" if value is not None else "invalid_percentage_representation"
            elif row.get("input_type") == "integer" and value not in (None, ""):
                value = _normalize_integer(value)
                value_status = "present" if value is not None else "invalid_integer_representation"
            elif row.get("input_type") == "month_day" and value not in (None, ""):
                value = _normalize_month_day(value)
                value_status = "present" if value is not None else "invalid_month_day_representation"
            elif row.get("input_type") == "date" and value and re.fullmatch(r"[0-9]{8}", value):
                value = f"{value[:4]}-{value[4:6]}-{value[6:8]}"
            result.update(
                value=value,
                raw_value=raw_value,
                value_status=value_status,
                method="acroform_only",
                pdf_field_name=pdf_name,
                pdf_field_match_status="unique_exact_path",
                evidence=[
                    {"widget_id": f"widget:{widget['widget_index']}", **widget}
                    for widget in widgets_by_name.get(pdf_name, [])
                ],
            )
            results.append(result)
            continue
        repeated_enum_candidate = (
            row.get("input_type") == "multi_enum"
            and row.get("pdf_match_status") == "verified_checkbox_group"
            and row.get("dataset_match_status") == "verified_repeated_values"
        )
        if (row["dataset_match_status"] != "unique_name_candidate" and not repeated_enum_candidate) or not path:
            result.update(value=None, raw_value=None, value_status=row["dataset_match_status"], method=None)
            results.append(result)
            continue
        names = _pdf_name_candidates(row["field_name"], pdf_names)
        dataset_only = row.get("pdf_match_status") == "xfa_dataset_only_exact_path"
        pdf_name = None if dataset_only else (
            row.get("pdf_field_name_candidate") or (names[0] if len(names) == 1 else None)
        )
        is_repeated_enum = (
            row.get("input_type") == "multi_enum"
            and row.get("pdf_match_status") == "verified_checkbox_group"
            and row.get("dataset_match_status") == "verified_repeated_values"
        )
        if is_repeated_enum and path not in repeated_dataset_values:
            result.update(
                value=None,
                raw_value=None,
                value_status="dataset_value_unavailable",
                method="xfa_repeated_dataset",
            )
            result["checks"].append({
                "code": "xfa_dataset_read_failed",
                "detail": repeated_dataset_read_failures.get(path, "dataset path was not read"),
            })
            results.append(result)
            continue
        if not is_repeated_enum and path not in dataset_values:
            result.update(
                value=None,
                raw_value=None,
                value_status="dataset_value_unavailable",
                method="xfa_dataset",
            )
            result["checks"].append({
                "code": "xfa_dataset_read_failed",
                "detail": dataset_read_failures.get(path, "dataset path was not read"),
            })
            results.append(result)
            continue
        xfa_value = repeated_dataset_values[path] if is_repeated_enum else dataset_values[path]
        if is_repeated_enum:
            options = [option for option in row.get("options", [])
                       if not option.get("is_placeholder") and not option.get("is_separator")]
            widget_fields = row.get("pdf_widget_fields") or []
            instances = row.get("xfa_instances") or []
            valid_group = len(options) == len(widget_fields) == len(instances) == len(xfa_value)
            selected_values: list[str] = []
            checked_names: list[str] = []
            raw_states: list[dict[str, Any]] = []
            mismatch = False
            for option, widget, instance, xfa_item in zip(
                options, widget_fields, instances, xfa_value, strict=False
            ):
                xfa_states = instance.get("control_states") or []
                appearance_states = widget.get("appearance_states") or []
                on_states = [state for state in appearance_states if state != "/Off"]
                raw_pdf_state = widget_states.get(widget["field_name"])
                if (len(xfa_states) < 2 or not xfa_states[0].get("value")
                        or not xfa_states[1].get("value") or len(on_states) != 1
                        or "/Off" not in appearance_states):
                    valid_group = False
                    continue
                xfa_on, xfa_off = xfa_states[0]["value"], xfa_states[1]["value"]
                if xfa_item == xfa_on:
                    xfa_checked = True
                elif xfa_item == xfa_off:
                    xfa_checked = False
                else:
                    valid_group = False
                    continue
                if raw_pdf_state == on_states[0]:
                    pdf_checked = True
                    checked_names.append(widget["field_name"])
                elif raw_pdf_state == "/Off":
                    pdf_checked = False
                else:
                    valid_group = False
                    continue
                if xfa_checked != pdf_checked:
                    mismatch = True
                if xfa_checked:
                    selected_values.append(option["option_value"])
                raw_states.append({"field_name": widget["field_name"], "xfa": xfa_item,
                                   "pdf": raw_pdf_state})
            if not valid_group:
                status, value = "unsupported_state_mapping", None
            elif mismatch:
                status, value = "conflicting", None
            elif selected_values:
                status, value = "present", selected_values
            else:
                status, value = "blank", []
            result.update(value=value, raw_value={"xfa": xfa_value, "pdf_widgets": raw_states},
                          value_status=status, method="xfa_repeated_dataset_and_acroform_checkbox_group",
                          pdf_field_name=None,
                          pdf_field_names=[widget["field_name"] for widget in widget_fields],
                          pdf_field_match_status="verified_checkbox_group",
                          evidence=[
                              {"widget_id": f"widget:{evidence['widget_index']}", **evidence}
                              for widget in widget_fields
                              for evidence in widgets_by_name.get(widget["field_name"], [])
                          ])
            results.append(result)
            continue
        if row.get("input_type") == "enum" and row.get("pdf_match_status") == "verified_checkbox_group":
            widget_fields = row.get("pdf_widget_fields") or []
            options = [option for option in row.get("options", [])
                       if not option.get("is_placeholder") and not option.get("is_separator")]
            checked: list[str] = []
            raw_states: list[dict[str, Any]] = []
            valid_group = bool(widget_fields) and len(widget_fields) == len(options)
            for widget in widget_fields:
                widget_name = widget["field_name"]
                appearance_states = widget.get("appearance_states") or []
                on_states = [state for state in appearance_states if state != "/Off"]
                raw_state = widget_states.get(widget_name)
                if len(on_states) != 1 or "/Off" not in appearance_states or raw_state not in {*on_states, "/Off"}:
                    valid_group = False
                elif raw_state == on_states[0]:
                    checked.append(widget_name)
                raw_states.append({"field_name": widget_name, "state": raw_state})
            selected = next((option for option in options if option["option_value"] == xfa_value), None)
            if not valid_group:
                result.update(value=None, raw_value={"xfa": xfa_value, "pdf_widgets": raw_states},
                              value_status="unsupported_state_mapping", method="xfa_dataset_and_acroform_checkbox_group")
            elif xfa_value in (None, "", "0") and not checked:
                result.update(value=None, raw_value={"xfa": xfa_value, "pdf_widgets": raw_states},
                              value_status="blank", method="xfa_dataset_and_acroform_checkbox_group")
            elif selected and len(checked) == 1 and widget_fields[options.index(selected)]["field_name"] == checked[0]:
                result.update(value=xfa_value, raw_value={"xfa": xfa_value, "pdf_widgets": raw_states},
                              value_status="present", method="xfa_dataset_and_acroform_checkbox_group")
            else:
                result.update(value=None, raw_value={"xfa": xfa_value, "pdf_widgets": raw_states},
                              value_status="conflicting" if checked or xfa_value else "unmapped_control_state",
                              method="xfa_dataset_and_acroform_checkbox_group")
            result["pdf_field_name"] = None
            result["pdf_field_names"] = [widget["field_name"] for widget in widget_fields]
            result["pdf_field_match_status"] = "verified_checkbox_group"
            result["evidence"] = [
                {"widget_id": f"widget:{widget['widget_index']}", **evidence}
                for widget in widget_fields
                for evidence in widgets_by_name.get(widget["field_name"], [])
            ]
            results.append(result)
            continue
        if len(names) > 1 and not pdf_name and not dataset_only:
            result.update(
                value=None,
                raw_value={"xfa": xfa_value, "pdf_field_candidates": names},
                value_status="ambiguous_pdf_field",
                method="xfa_dataset",
                pdf_field_name=None,
                pdf_field_match_status="ambiguous_name_candidates",
                evidence=[],
            )
            results.append(result)
            continue
        field = pdf_values.get(pdf_name) if pdf_name else None
        pdf_value_obj = field.get("/V") if field is not None else None
        pdf_value = str(pdf_value_obj) if pdf_value_obj is not None else None
        if row.get("input_type") == "boolean":
            xfa_checkbox_mapping = (
                _t1135_pure_xfa_checkbox_mapping(row) if pdf_name is None else None
            )
            if xfa_checkbox_mapping is not None:
                if xfa_value in (None, ""):
                    result.update(value=None, raw_value=xfa_value, value_status="blank",
                                  method="xfa_dataset_boolean")
                elif xfa_value == xfa_checkbox_mapping["xfa_on"]:
                    result.update(value=True, raw_value=xfa_value, value_status="present",
                                  method="xfa_dataset_boolean")
                elif xfa_value == xfa_checkbox_mapping["xfa_off"]:
                    result.update(value=False, raw_value=xfa_value, value_status="present",
                                  method="xfa_dataset_boolean")
                else:
                    result.update(value=None, raw_value=xfa_value,
                                  value_status="unsupported_state_mapping",
                                  method="xfa_dataset_boolean")
                result["pdf_field_name"] = None
                result["pdf_field_match_status"] = "no_acroform_field"
                result["evidence"].extend({
                    "page_index": geometry["page_index"],
                    "bbox": [geometry["x0"], geometry["y0"], geometry["x1"], geometry["y1"]],
                    "coordinate_space": geometry["coordinate_space"],
                    "page_width_points": geometry["page_width_points"],
                    "page_height_points": geometry["page_height_points"],
                    "renderer": geometry["renderer"],
                    "renderer_version": geometry["renderer_version"],
                    "geometry_extraction_method": geometry["extraction_method"],
                    "pdfjs_field_id": geometry["pdfjs_field_id"],
                } for geometry in row.get("xfa_geometry", []))
                results.append(result)
                continue
            mapping = _checkbox_state_mapping(row, field)
            if mapping is None:
                result.update(
                    value=None,
                    raw_value={"xfa": xfa_value, "pdf": pdf_value},
                    value_status="unsupported_state_mapping",
                    method="xfa_dataset_and_acroform",
                )
            else:
                xfa_boolean = (
                    False if mapping.get("blank_is_off") and xfa_value in (None, "") else
                    True if xfa_value == mapping["xfa_on"] else
                    False if xfa_value == mapping["xfa_off"] else None
                )
                pdf_boolean = (
                    True if pdf_value == mapping["pdf_on"] else
                    False if pdf_value == mapping["pdf_off"] else None
                )
                if mapping.get("widget_kind") == "radio_group":
                    if xfa_value in (None, "") and pdf_boolean is None:
                        result.update(value=None, raw_value={"xfa": xfa_value, "pdf": pdf_value},
                                      value_status="blank", method="xfa_dataset_and_acroform")
                    elif pdf_boolean is not None and xfa_boolean in (None, pdf_boolean):
                        result.update(value=pdf_boolean, raw_value={"xfa": xfa_value, "pdf": pdf_value},
                                      value_status="present", method="xfa_dataset_and_acroform")
                    elif xfa_boolean is not None and pdf_boolean is None:
                        result.update(value=None, raw_value={"xfa": xfa_value, "pdf": pdf_value},
                                      value_status="conflicting", method="xfa_dataset_and_acroform")
                    else:
                        result.update(value=None, raw_value={"xfa": xfa_value, "pdf": pdf_value},
                                      value_status="conflicting", method="xfa_dataset_and_acroform")
                elif xfa_boolean is None:
                    result.update(value=None, raw_value={"xfa": xfa_value, "pdf": pdf_value},
                                  value_status="unmapped_control_state", method="xfa_dataset_and_acroform")
                elif pdf_boolean is not None and pdf_boolean != xfa_boolean:
                    result.update(value=None, raw_value={"xfa": xfa_value, "pdf": pdf_value},
                                  value_status="conflicting", method="xfa_dataset_and_acroform")
                else:
                    result.update(value=xfa_boolean, raw_value={"xfa": xfa_value, "pdf": pdf_value},
                                  value_status="present", method="xfa_dataset_and_acroform")
            result["pdf_field_name"] = pdf_name
            result["evidence"] = [
                {"widget_id": f"widget:{widget['widget_index']}", **widget}
                for widget in widgets_by_name.get(pdf_name, [])
            ] if pdf_name else []
            result["pdf_field_match_status"] = row.get("pdf_match_status") or ("unique_name_candidate" if pdf_name else "unmapped")
            results.append(result)
            continue
        decimal_equivalent = (
            row.get("input_type") == "decimal"
            and _normalize_decimal(xfa_value, row["language"], canonical_xfa=True) is not None
            and _normalize_decimal(xfa_value, row["language"], canonical_xfa=True)
            == _normalize_decimal(pdf_value, row["language"])
        )
        percentage_equivalent = (
            row.get("input_type") == "percentage"
            and _percentage_representations_equivalent(xfa_value, pdf_value)
        )
        if xfa_value and pdf_value and xfa_value != pdf_value and not decimal_equivalent and not percentage_equivalent:
            result.update(
                value=None,
                raw_value={"xfa": xfa_value, "pdf": pdf_value},
                value_status="conflicting",
                method="xfa_dataset_and_acroform",
            )
        else:
            value = (
                pdf_value if percentage_equivalent
                else xfa_value if xfa_value not in (None, "")
                else pdf_value
            )
            raw_dataset_value = value
            if row.get("input_type") == "date" and value and re.fullmatch(r"[0-9]{8}", value):
                value = f"{value[:4]}-{value[4:6]}-{value[6:8]}"
            raw_value = ({"xfa": xfa_value, "pdf": pdf_value}
                         if decimal_equivalent or (percentage_equivalent and xfa_value != pdf_value)
                         else raw_dataset_value if row.get("input_type") == "date" else value)
            value_status = "present" if value not in (None, "") else "blank"
            if row.get("input_type") == "percentage" and value not in (None, ""):
                value = _normalize_percentage(value)
                value_status = "present" if value is not None else "invalid_percentage_representation"
            elif row.get("input_type") == "integer" and value not in (None, ""):
                value = _normalize_integer(value)
                value_status = "present" if value is not None else "invalid_integer_representation"
            result.update(
                value=value,
                raw_value=raw_value,
                value_status=value_status,
                method="xfa_dataset_and_acroform" if pdf_name else "xfa_dataset",
            )
        result["pdf_field_name"] = pdf_name
        result["evidence"] = [
            {"widget_id": f"widget:{widget['widget_index']}", **widget}
            for widget in widgets_by_name.get(pdf_name, [])
        ] if pdf_name else []
        result["evidence"].extend({
            "page_index": geometry["page_index"],
            "bbox": [geometry["x0"], geometry["y0"], geometry["x1"], geometry["y1"]],
            "coordinate_space": geometry["coordinate_space"],
            "page_width_points": geometry["page_width_points"],
            "page_height_points": geometry["page_height_points"],
            "renderer": geometry["renderer"],
            "renderer_version": geometry["renderer_version"],
            "geometry_extraction_method": geometry["extraction_method"],
            "pdfjs_field_id": geometry["pdfjs_field_id"],
        } for geometry in row.get("xfa_geometry", []))
        result["pdf_field_match_status"] = row.get("pdf_match_status") or ("unique_name_candidate" if pdf_name else (
            "ambiguous_name_candidates" if names else "unmapped"
        ))
        results.append(result)
    return results


def read_form(
    pdf_path: Path | str,
    database: Path | str,
    form_id: str | None = None,
    edition_id: str | None = None,
    language: str | None = None,
    field_ids: Sequence[str] | None = None,
    artifact_sha256: str | None = None,
) -> dict[str, Any]:
    """Read catalogued XFA fields while preserving blank/unmapped/conflict states."""
    artifact = _identify_read_artifact(
        pdf_path, database, form_id, edition_id, language, artifact_sha256
    )
    form_id = artifact["form_id"]
    edition_id = artifact["edition_id"]
    language = artifact["language"]
    reader, actual_sha256 = _verify_pdf(pdf_path, artifact["xfa_template_sha256"])
    with sqlite3.connect(database) as db:
        db.row_factory = sqlite3.Row
        artifact_coverage = _artifact_coverage(db, artifact["sha256"])
    fields, pdf_names, widgets_by_name = _catalog_fields(
        database, artifact["sha256"], language, artifact_coverage,
    )
    all_field_ids = {field["field_id"] for field in fields}
    excluded_controls = _excluded_read_controls(database, artifact["sha256"], fields)
    excluded_ids = {item["field_id"] for item in excluded_controls}
    if field_ids:
        requested = set(field_ids)
        unknown = requested - all_field_ids
        if unknown:
            raise ValueError(f"unknown field ids: {', '.join(sorted(unknown))}")
        fields = [field for field in fields
                  if field["field_id"] in requested and field["field_id"] not in excluded_ids]
        excluded_controls = [item for item in excluded_controls if item["field_id"] in requested]
    else:
        fields = [field for field in fields if field["field_id"] not in excluded_ids]
    results = _read_value_rows(pdf_path, reader, fields, pdf_names, widgets_by_name)
    if any(field.get("identifier_kind") == "gifi_code_slot" for field in results):
        with sqlite3.connect(database) as db:
            db.row_factory = sqlite3.Row
            code_rows = [dict(row) for row in db.execute(
                "SELECT d.gifi_code, d.section_key, d.required_on_schedule, d.required_by_guide, d.list_scope, "
                "d.review_status, d.extraction_method, COALESCE(gl.description, l.description) AS description, "
                "l.description AS printed_schedule_description, gl.detail_text, "
                "CASE WHEN gl.guide_source_id IS NOT NULL THEN gs.sha256 ELSE l.sha256 END AS source_sha256, "
                "CASE WHEN gl.guide_source_id IS NOT NULL THEN NULL ELSE l.source_page_index END AS source_page_index, "
                "COALESCE(gl.localization_status, l.localization_status) AS localization_status, "
                "gl.guide_source_id, gl.section_keys_json "
                "FROM gifi_code_definitions d LEFT JOIN gifi_code_localizations l "
                "ON l.edition_id=d.edition_id AND l.gifi_code=d.gifi_code AND l.language=? "
                "LEFT JOIN gifi_code_guide_localizations gl ON gl.edition_id=d.edition_id "
                "AND gl.gifi_code=d.gifi_code AND gl.language=? AND gl.guide_source_id=("
                "SELECT guide_source_id FROM guide_sources WHERE consumer_form_id=? "
                "AND consumer_edition_id=d.edition_id AND guide_form_id='RC4088' AND language=? "
                "ORDER BY acquired_at DESC, sha256 DESC LIMIT 1) "
                "LEFT JOIN guide_sources gs ON gs.guide_source_id=gl.guide_source_id "
                "WHERE d.edition_id=? AND (gl.guide_source_id IS NOT NULL OR l.sha256 IS NOT NULL) "
                "ORDER BY d.gifi_code", (language, language, form_id, language, edition_id)
            )]
            for code in code_rows:
                code["section_keys"] = json.loads(
                    code.pop("section_keys_json") or json.dumps([code["section_key"]])
                )
        definitions = {item["gifi_code"]: item for item in code_rows}
        for field in results:
            if field.get("identifier_kind") != "gifi_code_slot":
                continue
            value = field.get("value")
            definition = definitions.get(value) if value is not None else None
            if value in (None, ""):
                lookup_status = "not_evaluated_blank"
            elif not re.fullmatch(r"[0-9]{4}", value):
                lookup_status = "invalid_format"
            elif definition is not None:
                lookup_status = (
                    "matched_official_gifi_code"
                    if definition["list_scope"] == "full_rc4088_appendix_a"
                    else "matched_common_code"
                )
            elif not code_rows:
                lookup_status = "not_evaluated_no_catalog"
            else:
                full_list = any(item["list_scope"] == "full_rc4088_appendix_a" for item in code_rows)
                lookup_status = "not_found_in_full_gifi_list" if full_list else "not_found_in_common_codes_subset"
            table_section = (field.get("printed_identifier") or "").rsplit("-row", 1)[0]
            allowed_gifi_sections = {
                "assets": {"current_assets", "capital_assets", "long_term_assets"},
                "liabilities": {"current_liabilities", "long_term_liabilities"},
                "shareholder_equity": {"equity"},
                "retained_earnings": {"retained_earnings"},
            }.get(table_section, set())
            if definition is None:
                section_status = "unresolved_without_code_definition"
            elif set(definition.get("section_keys", [definition["section_key"]])) & allowed_gifi_sections:
                section_status = "candidate_section_match"
            else:
                section_status = "candidate_section_mismatch"
            field["gifi_code_lookup"] = {
                "code": value,
                "language": language,
                "status": lookup_status,
                "list_scope": definition["list_scope"] if definition else (
                    "full_rc4088_appendix_a" if any(
                        item["list_scope"] == "full_rc4088_appendix_a" for item in code_rows
                    ) else "common_codes_only" if code_rows else None
                ),
                "definition": definition,
                "table_section": table_section,
                "section_alignment_status": section_status,
                "section_alignment_method": "schedule-table-to-gifi-heading-map-v1",
            }
    issues = [
        {"field_id": field["field_id"], "code": field["value_status"]}
        for field in results if field["value_status"] not in {"present", "blank"}
    ]
    with sqlite3.connect(database) as db:
        db.row_factory = sqlite3.Row
        capability_rows = db.execute(
            "SELECT capability, status FROM edition_capabilities "
            "WHERE edition_id=? AND language=? ORDER BY capability",
            (edition_id, language),
        ).fetchall()
        semantic_field_count = db.execute(
            "SELECT count(DISTINCT b.field_id) FROM field_bindings b "
            "JOIN semantic_fields s USING(field_id) WHERE b.sha256=?",
            (artifact["sha256"],),
        ).fetchone()[0]
    capability_status = {row["capability"]: row["status"] for row in capability_rows}
    return {
        "contract_version": "2",
        "operation": "read",
        "document": {
            "family": artifact["family"],
            "form_id": form_id,
            "edition_id": edition_id,
            "language": language,
            "sha256": actual_sha256,
        },
        "status": "partial" if issues else "complete_for_selected_fields",
        "coverage": {
            "read_capability_status": capability_status.get("read", "unsupported"),
            "fill_capability_status": capability_status.get("fill", "unsupported"),
            "accounting_status": artifact_coverage["accounting_status"],
            "semantic_coverage_status": artifact_coverage["semantic_coverage_status"],
            "semantic_field_count": semantic_field_count,
            "returned_field_count": len(results),
            "unclassified_pdf_fields": artifact_coverage["counts"]["unclassified_pdf_fields"],
            "unclassified_widgets": artifact_coverage["counts"]["unclassified_widgets"],
            "unclassified_xfa_fields": artifact_coverage["counts"]["unclassified_xfa_fields"],
            "unresolved_xfa_fields": artifact_coverage["counts"]["unresolved_xfa_fields"],
        },
        "fields": results,
        "excluded_controls": excluded_controls,
        "issues": issues,
        "tax_validation_status": "not_implemented",
    }


def _validate_input_value(field: Mapping[str, Any], value: Any) -> Any:
    value_type = field.get("input_type")
    if value_type == "boolean":
        states = field.get("control_states") or []
        if field.get("pdf_match_status") == "verified_single_checkbox":
            widgets = field.get("pdf_widget_fields") or []
            appearances = widgets[0].get("appearance_states") or [] if len(widgets) == 1 else []
            valid_single_checkbox = (
                field.get("control_type") == "checkButton" and len(states) == 1
                and states[0].get("value") == "1" and len(widgets) == 1
                and len([state for state in appearances if state != "/Off"]) == 1
                and "/1" in appearances and "/Off" in appearances
            )
            if not valid_single_checkbox:
                raise ValueError(f"field {field['field_id']!r} has unsupported fill type or control states")
            if isinstance(value, bool):
                return value
            if isinstance(value, str) and value in {"true", "false"}:
                return value == "true"
            raise ValueError(f"field {field['field_id']!r} requires a Boolean value")
        valid_two_state = (
            len(states) == 2
            and all(isinstance(state.get("value"), str) and state["value"] for state in states)
            and states[0]["value"] != states[1]["value"]
        )
        valid_default_mapped_state = (
            field.get("control_type") == "checkButton"
            and len(states) > 2
            and len({state.get("value") for state in states}) == len(states)
            and all(isinstance(state.get("value"), str) and state["value"] for state in states)
            and sum(state.get("is_default") is True for state in states) == 1
            and not states[0].get("is_default")
        )
        if not (valid_two_state or valid_default_mapped_state):
            raise ValueError(f"field {field['field_id']!r} has unsupported fill type or control states")
        if isinstance(value, bool):
            return value
        if isinstance(value, str) and value in {"true", "false"}:
            return value == "true"
        raise ValueError(f"field {field['field_id']!r} requires a Boolean value")
    if value_type == "multi_enum":
        if not isinstance(value, (list, tuple)) or any(not isinstance(item, str) for item in value):
            raise ValueError(f"field {field['field_id']!r} requires a list of choice values")
        choices = [option for option in field.get("options", [])
                   if option.get("mapping_status") == "verified_repeated_checkbox_enum"
                   and not option.get("is_placeholder") and not option.get("is_separator")]
        selectable = [option["option_value"] for option in choices]
        if not selectable:
            raise ValueError(f"field {field['field_id']!r} has no verified choice values")
        if len(value) != len(set(value)):
            raise ValueError(f"field {field['field_id']!r} does not allow duplicate choices")
        if not set(value).issubset(selectable):
            raise ValueError(f"field {field['field_id']!r} requires verified choice values")
        selected = set(value)
        return [option for option in selectable if option in selected]
    if not isinstance(value, str):
        raise ValueError(f"field {field['field_id']!r} must be supplied as a string")
    max_length = field.get("max_length")
    if max_length is not None and len(value) > max_length:
        raise ValueError(f"field {field['field_id']!r} exceeds max_length {max_length}")
    if value_type not in {
        "text", "integer", "decimal", "percentage", "date", "month_day", "enum", "identifier", "year",
    }:
        raise ValueError(f"field {field['field_id']!r} has unsupported fill type {value_type!r}")
    if value_type == "text" and field.get("format_picture") == "text{9999}" and not re.fullmatch(r"[0-9]{4}", value):
        raise ValueError(f"field {field['field_id']!r} requires a four-digit month/day string")
    if value_type == "integer":
        if not re.fullmatch(r"[0-9]+", value):
            raise ValueError(f"field {field['field_id']!r} requires a non-negative integer string")
    elif value_type == "year":
        if not re.fullmatch(r"[0-9]{4}", value):
            raise ValueError(f"field {field['field_id']!r} requires a four-digit year string")
    elif value_type == "enum":
        verified_group = field.get("pdf_match_status") == "verified_checkbox_group"
        allowed_mapping_statuses = (
            {
                "mapped_by_xfa_saved_item_order",
                "verified_pdfjs_rendered_option",
                "verified_widget_order_label",
                "verified_repeated_checkbox_enum",
            }
            if verified_group else {
                "mapped_by_xfa_saved_item_order",
                "verified_pdfjs_rendered_option",
                "verified_native_pdf_export_order",
                    "mapped_by_official_cra_t4a_box015_code_list",
            }
        )
        selectable = {
            option["option_value"] for option in field.get("options", [])
            if option["mapping_status"] in allowed_mapping_statuses
            and not option["is_placeholder"] and not option["is_separator"]
        }
        if not selectable:
            raise ValueError(f"field {field['field_id']!r} has no verified choice values")
        if value not in selectable:
            raise ValueError(f"field {field['field_id']!r} requires one of its verified choice values")
    elif value_type in {"decimal", "percentage"}:
        if not re.fullmatch(r"-?(?:\d+(?:\.\d*)?|\.\d+)", value):
            label = "percentage" if value_type == "percentage" else "decimal"
            raise ValueError(f"field {field['field_id']!r} requires a {label} string")
        try:
            if not Decimal(value).is_finite():
                raise ValueError
        except (InvalidOperation, ValueError) as exc:
            label = "percentage" if value_type == "percentage" else "decimal"
            raise ValueError(f"field {field['field_id']!r} requires a finite {label} string") from exc
    elif value_type == "date":
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            raise ValueError(f"field {field['field_id']!r} requires an ISO date string")
        try:
            date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError(f"field {field['field_id']!r} requires an ISO date string") from exc
    elif value_type == "month_day":
        if _normalize_month_day(value) is None:
            raise ValueError(f"field {field['field_id']!r} requires a valid MMDD month/day string")
    elif value_type == "identifier":
        picture = field.get("format_picture") or ""
        numeric_picture = re.search(r"num\{([z9]+)\}", picture)
        max_digits = (
            max_length if isinstance(max_length, int) and max_length > 0
            else len(numeric_picture.group(1)) if numeric_picture
            else 16
        )
        text_mask = None
        mask = ""
        program_account_label = False
        if field.get("identifier_kind") == "gifi_code_slot":
            valid_identifier = re.fullmatch(r"[0-9]{4}", value)
        else:
            label = " ".join(str(field.get(key) or "") for key in
                              ("accessible_label", "description", "filling_instructions")).casefold()
            program_account_label = (
                ("9 digits" in label and "2 letters" in label and "4 digits" in label)
                or ("9 chiffres" in label and "2 lettres" in label and "4 chiffres" in label)
            )
            if program_account_label:
                valid_identifier = re.fullmatch(
                    r"[0-9]{9}\s?[A-Za-z]{2}\s?[0-9]{4}", value
                )
            else:
                text_mask = re.fullmatch(r"text\{([^}]+)\}", picture, re.IGNORECASE)
                mask = text_mask.group(1) if text_mask else ""
                if mask and re.search(r"[A9]", mask, re.IGNORECASE):
                    pieces = []
                    for character in mask:
                        if character == "9":
                            pieces.append(r"[0-9]")
                        elif character.upper() == "A":
                            pieces.append(r"[A-Za-z]")
                        elif character.isspace():
                            # XFA text pictures use spaces as visual grouping
                            # separators; accept either the grouped or compact ID.
                            pieces.append(r"\s?")
                        else:
                            pieces.append(re.escape(character))
                    valid_identifier = re.fullmatch("".join(pieces), value)
                else:
                    valid_identifier = re.fullmatch(rf"[0-9]{{1,{max_digits}}}", value)
        if not valid_identifier:
            if field.get("identifier_kind") == "gifi_code_slot":
                requirement = "exactly four digits"
            elif program_account_label:
                requirement = "9 digits, 2 letters, and 4 digits"
            elif text_mask and re.search(r"[A9]", mask, re.IGNORECASE):
                requirement = f"a string matching the source format {picture!r}"
            else:
                requirement = f"at most {max_digits} digits"
            identifier_kind = (
                "identifier string" if text_mask and re.search(r"[A9]", mask, re.IGNORECASE)
                    else "identifier string" if program_account_label
                    else "digit identifier string"
            )
            raise ValueError(f"field {field['field_id']!r} requires a {identifier_kind} of {requirement}")
    return value


def _protected_duplicate_pdf_aliases(
    db: sqlite3.Connection, artifact_sha256: str, pdf_fields: Mapping[str, Any],
) -> dict[str, list[tuple[str, str, str, str | None]]]:
    """Find exact protected slip-copy PDF fields sharing an editable Slip 1 dataset leaf."""
    xfa_rows = db.execute(
        "SELECT template_path, input_type, control_type, dataset_path_candidate, "
        "dataset_match_status, bind_match, access FROM xfa_fields WHERE sha256=?",
        (artifact_sha256,),
    ).fetchall()
    protected_by_binding: dict[tuple[str, str, str], list[tuple[str, tuple[Any, ...]]]] = {}
    for row in xfa_rows:
        path, value_type, control_type, dataset_path, match, bind_match, access = row
        if (dataset_path and match == "unique_name_candidate" and bind_match == "global"
                and access == "protected"
                and re.fullmatch(r"form1\.Page1\.Slip[2-9]\..+", path)):
            protected_by_binding.setdefault(
                (value_type, control_type, dataset_path), []
            ).append((path, row))
    pdf_names_by_path: dict[str, list[str]] = {}
    for name in pdf_fields:
        pdf_names_by_path.setdefault(re.sub(r"\[\d+\]", "", name), []).append(name)
    aliases: dict[str, list[tuple[str, str, str, str | None]]] = {}
    for primary in xfa_rows:
        path, value_type, control_type, dataset_path, match, bind_match, access = primary
        if (not path.startswith("form1.Page1.Slip1.") or not dataset_path
                or match != "unique_name_candidate" or bind_match != "global"
                or access in {"protected", "readOnly"}):
            continue
        primary_names = pdf_names_by_path.get(path, [])
        if len(primary_names) != 1:
            continue
        primary_pdf = pdf_fields[primary_names[0]]
        binding = (value_type, control_type, dataset_path)
        for duplicate_path, duplicate in protected_by_binding.get(binding, []):
            duplicate_names = pdf_names_by_path.get(duplicate_path, [])
            if len(duplicate_names) != 1:
                continue
            duplicate_pdf = pdf_fields[duplicate_names[0]]
            if (str(primary_pdf.get("/FT")) != str(duplicate_pdf.get("/FT"))
                    or not (int(duplicate_pdf.get("/Ff") or 0) & 1)):
                continue
            if str(duplicate_pdf.get("/FT")) not in {"/Tx", "/Ch", "/Btn"}:
                continue
            aliases.setdefault(path, []).append((dataset_path, duplicate_names[0], value_type, None))
    for alias in _protected_slip_copy_aliases(db, artifact_sha256):
        if alias["method"] != "verified_protected_t3_structural_copy_alias_v1":
            continue
        source = db.execute(
            "SELECT b.template_path, b.dataset_path_candidate, x.input_type "
            "FROM field_bindings b JOIN xfa_fields x "
            "ON x.sha256=b.sha256 AND x.template_path=b.template_path "
            "WHERE b.sha256=? AND b.field_id=?",
            (artifact_sha256, alias["field_id"]),
        ).fetchone()
        if source is None or source[0] != alias["source_template_path"]:
            continue
        aliases.setdefault(source[0], []).append(
            (source[1], alias["pdf_field_name"], source[2], alias["dataset_path_candidate"]),
        )
    return aliases


def _fill_form_impl(
    template_path: Path | str,
    values: Mapping[str, Any],
    output_path: Path | str,
    database: Path | str,
    form_id: str,
    edition_id: str,
    language: str,
    artifact_sha256: str | None = None,
) -> dict[str, Any]:
    """Validate catalog field IDs, fill a verified edition, and report readback."""
    if not isinstance(values, Mapping) or not values:
        raise ValueError("values must be a non-empty object keyed by catalog field_id")
    artifact = _edition_artifact(database, form_id, edition_id, language, artifact_sha256)
    reader, template_hash = _verify_pdf(template_path, artifact["xfa_template_sha256"])
    signature_policy, signature_evidence = ensure_unsigned_reader(reader)
    if template_hash != artifact["sha256"]:
        raise ValueError("fill template bytes do not match the selected catalog artifact")
    mapping_hash = _mapping_sha256(database, artifact["sha256"], edition_id, language)
    if Path(template_path).resolve() == Path(output_path).resolve():
        raise ValueError("output PDF must not overwrite its source template")
    fields, pdf_names, _ = _catalog_fields(database, artifact["sha256"], language)
    pure_xfa = artifact["field_count"] == 0 and artifact["widget_count"] == 0 and artifact["has_xfa"]
    by_id = {field["field_id"]: field for field in fields}
    unknown = set(values) - set(by_id)
    if unknown:
        raise ValueError(f"unknown field ids: {', '.join(sorted(unknown))}")
    dataset_values: dict[str, str] = {}
    dataset_repeated_values: dict[str, list[str]] = {}
    pdf_field_names: dict[str, str] = {}
    pdf_field_path_aliases: set[str] = set()
    pdf_checkbox_states: dict[str, dict[str, str]] = {}
    pdf_checkbox_groups: dict[str, list[dict[str, str]]] = {}
    acroform_values: dict[str, str] = {}
    acroform_radio_groups: dict[str, dict[str, Any]] = {}
    acroform_button_states: dict[str, str] = {}
    protected_xfa_alias_values: dict[str, str] = {}
    pdf_fields = reader.get_fields() or {}
    with sqlite3.connect(database) as db:
        protected_duplicate_aliases = _protected_duplicate_pdf_aliases(
            db, artifact["sha256"], pdf_fields,
        )
    validated_values: dict[str, Any] = {}
    for field_id, raw_value in values.items():
        field = by_id[field_id]
        accounting_reason = _field_accounting_reason(field.get("field_name"))
        if accounting_reason != "semantic_mapping_unreviewed":
            raise ValueError(
                f"field {field_id!r} is not a tax-data field ({accounting_reason})"
            )
        if field.get("access") in {"protected", "readOnly"} or field.get("binding_status") in {
            "candidate_read_only_calculated", "candidate_read_only_instruction", "candidate_read_only_static",
        }:
            raise ValueError(f"field {field_id!r} is read-only")
        if field.get("binding_status") == "candidate_shared_xfa_alias_unwritable":
            raise ValueError(
                f"field {field_id!r} cannot be written independently because its XFA value is shared"
            )
        value = _validate_input_value(field, raw_value)
        validated_values[field_id] = value
        binding_value = value
        if field.get("input_type") == "date" and field.get("format_picture") == "text{99999999}":
            binding_value = value.replace("-", "")
        if (
            field["dataset_match_status"] in {
                "explicit_no_bind", "acroform_only_exact_path", "ambiguous_template_instances",
                "ambiguous_name_candidates", "unique_name_candidate", "unmapped",
            }
            and (field.get("bind_match") in {None, "none"}
                 or field["dataset_match_status"] in {
                     "acroform_only_exact_path", "ambiguous_template_instances", "unmapped"
                 })
            and field.get("binding_status") == "candidate_acroform_only"
            and (field.get("pdf_field_name_candidate") or (
                field.get("input_type") in {"enum", "multi_enum"}
                and field.get("pdf_match_status") == "verified_checkbox_group"
            ))
        ):
            pdf_name = field["pdf_field_name_candidate"]
            if field.get("pdf_match_status") == "verified_single_checkbox":
                widgets = field.get("pdf_widget_fields") or []
                appearances = widgets[0].get("appearance_states") or [] if len(widgets) == 1 else []
                on_states = [state for state in appearances if state != "/Off"]
                if (len(widgets) != 1 or widgets[0].get("field_name") != pdf_name
                        or len(on_states) != 1 or "/Off" not in appearances or "/1" not in on_states):
                    raise ValueError(f"field {field_id!r} has an unverified single checkbox mapping")
                selected_state = on_states[0] if value else "/Off"
                acroform_values[pdf_name] = selected_state
                acroform_button_states[pdf_name] = selected_state
                continue
            if (field.get("input_type") == "multi_enum"
                    and field.get("pdf_match_status") == "verified_checkbox_group"):
                options = [option for option in field.get("options", [])
                           if not option.get("is_placeholder") and not option.get("is_separator")]
                widgets = field.get("pdf_widget_fields") or []
                if (not options or len(options) != len(widgets)
                        or len({widget.get("field_name") for widget in widgets}) != len(widgets)):
                    raise ValueError(f"field {field_id!r} has an incomplete multi-select checkbox mapping")
                selected = set(value)
                for option, widget in zip(options, widgets, strict=True):
                    states = [state for state in widget.get("appearance_states", []) if state != "/Off"]
                    if len(states) != 1 or "/Off" not in widget.get("appearance_states", []):
                        raise ValueError(f"field {field_id!r} has an unverified checkbox appearance state")
                    name = widget["field_name"]
                    state = states[0] if option["option_value"] in selected else "/Off"
                    acroform_values[name] = state
                    acroform_button_states[name] = state
                continue
            if field.get("input_type") == "enum" and field.get("pdf_match_status") == "verified_checkbox_group":
                options = [option for option in field.get("options", [])
                           if not option.get("is_placeholder") and not option.get("is_separator")]
                widgets = field.get("pdf_widget_fields") or []
                if len(options) != len(widgets):
                    raise ValueError(f"field {field_id!r} has an incomplete radio group mapping")
                if pdf_name is None:
                    if len({widget["field_name"] for widget in widgets}) != len(widgets):
                        raise ValueError(f"field {field_id!r} has ambiguous independent button names")
                    matches = [index for index, option in enumerate(options) if option["option_value"] == value]
                    if len(matches) != 1:
                        raise ValueError(f"field {field_id!r} has no unique selected button option")
                    for index, (option, widget) in enumerate(zip(options, widgets, strict=True)):
                        states = [state for state in widget.get("appearance_states", []) if state != "/Off"]
                        if len(states) != 1 or "/Off" not in widget.get("appearance_states", []):
                            raise ValueError(f"field {field_id!r} has an unverified button appearance state")
                        name = widget["field_name"]
                        acroform_values[name] = option["option_value"]
                        acroform_button_states[name] = states[0] if index == matches[0] else "/Off"
                    continue
                matches = [index for index, option in enumerate(options) if option["option_value"] == value]
                on_states = []
                for widget in widgets:
                    states = [state for state in widget.get("appearance_states", []) if state != "/Off"]
                    if len(states) != 1 or "/Off" not in widget.get("appearance_states", []):
                        raise ValueError(f"field {field_id!r} has an unverified radio widget state")
                    on_states.append(states[0])
                if len(matches) != 1:
                    raise ValueError(f"field {field_id!r} has no unique selected radio option")
                acroform_values[pdf_name] = value
                acroform_radio_groups[pdf_name] = {"widget_on_states": on_states, "selected_index": matches[0]}
            else:
                acroform_values[pdf_name] = binding_value
        elif (
            field["dataset_match_status"] == "unique_name_candidate"
            or (field.get("input_type") == "multi_enum"
                and field.get("dataset_match_status") == "verified_repeated_values")
        ) and field["dataset_path_candidate"]:
            if field.get("input_type") == "multi_enum" and field.get("pdf_match_status") == "verified_checkbox_group":
                dataset_path = field["dataset_path_candidate"]
                if dataset_path in dataset_values or dataset_path in dataset_repeated_values:
                    raise ValueError(f"multiple fields resolve to dataset path {dataset_path!r}")
                widgets = field.get("pdf_widget_fields") or []
                options = [option for option in field.get("options", [])
                           if not option.get("is_placeholder") and not option.get("is_separator")]
                instances = field.get("xfa_instances") or []
                if not widgets or len(widgets) != len(options) or len(instances) != len(options):
                    raise ValueError(f"field {field_id!r} has an incomplete repeated checkbox mapping")
                selected = set(value)
                group = []
                repeated_values = []
                for option, widget, instance in zip(options, widgets, instances, strict=True):
                    xfa_states = instance.get("control_states") or []
                    on_states = [state for state in widget.get("appearance_states", []) if state != "/Off"]
                    if (len(xfa_states) < 2 or len(on_states) != 1
                            or not xfa_states[0].get("value") or not xfa_states[1].get("value")
                            or "/Off" not in widget.get("appearance_states", [])):
                        raise ValueError(f"field {field_id!r} has an unverified repeated checkbox state mapping")
                    xfa_on, xfa_off = xfa_states[0]["value"], xfa_states[1]["value"]
                    is_selected = option["option_value"] in selected
                    repeated_values.append(xfa_on if is_selected else xfa_off)
                    group.append({
                        "pdf_field_name": widget["field_name"],
                        "option_value": option["option_value"],
                        "xfa_on": xfa_on,
                        "xfa_off": xfa_off,
                        "pdf_on": on_states[0],
                        "pdf_off": "/Off",
                    })
                dataset_repeated_values[dataset_path] = repeated_values
                pdf_checkbox_groups[dataset_path] = group
                continue
            if field.get("input_type") == "enum" and field.get("pdf_match_status") == "verified_checkbox_group":
                dataset_path = field["dataset_path_candidate"]
                if dataset_path in dataset_values:
                    raise ValueError(f"multiple fields resolve to dataset path {dataset_path!r}")
                widgets = field.get("pdf_widget_fields") or []
                options = [option for option in field.get("options", [])
                           if not option.get("is_placeholder") and not option.get("is_separator")]
                if not widgets or len(widgets) != len(options):
                    raise ValueError(f"field {field_id!r} has an incomplete checkbox group mapping")
                group = []
                for option, widget in zip(options, widgets):
                    on_states = [state for state in widget.get("appearance_states", []) if state != "/Off"]
                    if len(on_states) != 1 or "/Off" not in widget.get("appearance_states", []):
                        raise ValueError(f"field {field_id!r} has an unverified widget appearance mapping")
                    group.append({"pdf_field_name": widget["field_name"], "option_value": option["option_value"],
                                  "pdf_on": on_states[0], "pdf_off": "/Off"})
                dataset_values[dataset_path] = value
                pdf_checkbox_groups[dataset_path] = group
                continue
            names = _pdf_name_candidates(field["field_name"], pdf_names)
            dataset_only = field.get("pdf_match_status") == "xfa_dataset_only_exact_path"
            pdf_name = None if dataset_only else (
                field.get("pdf_field_name_candidate") or (names[0] if len(names) == 1 else None)
            )
            if dataset_only:
                dataset_path = field["dataset_path_candidate"]
                if dataset_path in dataset_values:
                    raise ValueError(f"multiple fields resolve to dataset path {dataset_path!r}")
                dataset_values[dataset_path] = binding_value
                continue
            if pdf_name is None and pure_xfa and field.get("input_type") == "boolean":
                mapping = _t1135_pure_xfa_checkbox_mapping(field)
                if mapping is None:
                    raise ValueError(f"field {field_id!r} has no verified pure-XFA checkbox state mapping")
                dataset_path = field["dataset_path_candidate"]
                if dataset_path in dataset_values:
                    raise ValueError(f"multiple fields resolve to dataset path {dataset_path!r}")
                dataset_values[dataset_path] = mapping["xfa_on"] if value else mapping["xfa_off"]
                continue
            if pdf_name is None and pure_xfa and field.get("input_type") not in {"boolean", "multi_enum"}:
                dataset_path = field["dataset_path_candidate"]
                if dataset_path in dataset_values:
                    raise ValueError(f"multiple fields resolve to dataset path {dataset_path!r}")
                dataset_values[dataset_path] = binding_value
                continue
            if pdf_name is None:
                raise ValueError(f"field {field_id!r} has an ambiguous or missing PDF field path")
            dataset_path = field["dataset_path_candidate"]
            if dataset_path in dataset_values:
                raise ValueError(f"multiple fields resolve to dataset path {dataset_path!r}")
            if field.get("input_type") == "boolean":
                mapping = _checkbox_state_mapping(field, pdf_fields.get(pdf_name))
                if mapping is None:
                    raise ValueError(f"field {field_id!r} has no verified two-state PDF/XFA mapping")
                dataset_values[dataset_path] = mapping["xfa_on"] if value else mapping["xfa_off"]
                pdf_checkbox_states[dataset_path] = mapping
            else:
                dataset_values[dataset_path] = binding_value
            pdf_field_names[dataset_path] = pdf_name
            duplicate_aliases = protected_duplicate_aliases.get(field["template_path"], [])
            for alias_dataset_path, alias_pdf_name, alias_value_type, alias_target_dataset_path in duplicate_aliases:
                if alias_dataset_path != dataset_path or alias_value_type != field.get("raw_input_type"):
                    raise ValueError(f"field {field_id!r} has a mismatched protected slip-copy alias")
                if field.get("input_type") == "boolean":
                    mapping = pdf_checkbox_states.get(dataset_path)
                    if mapping is None:
                        raise ValueError(f"field {field_id!r} has no verified checkbox copy state")
                    xfa_value = dataset_values[dataset_path]
                    if xfa_value == mapping["xfa_on"]:
                        alias_state = mapping["pdf_on"]
                    elif xfa_value == mapping["xfa_off"]:
                        alias_state = mapping["pdf_off"]
                    else:
                        raise ValueError(f"field {field_id!r} has no protected-copy checkbox state")
                    acroform_values[alias_pdf_name] = alias_state
                    acroform_button_states[alias_pdf_name] = alias_state
                else:
                    acroform_values[alias_pdf_name] = binding_value
                if alias_target_dataset_path:
                    prior_value = protected_xfa_alias_values.get(alias_target_dataset_path)
                    if prior_value is not None and prior_value != binding_value:
                        raise ValueError(
                            f"protected XFA copy path {alias_target_dataset_path!r} has conflicting source values"
                        )
                    protected_xfa_alias_values[alias_target_dataset_path] = binding_value
            if field.get("pdf_match_status") == "verified_exact_dataset_pdf_alias":
                pdf_field_path_aliases.add(dataset_path)
        else:
            raise ValueError(f"field {field_id!r} has no verified writable field path")

    output = Path(output_path)
    for alias_path, alias_value in protected_xfa_alias_values.items():
        if alias_path in dataset_values and dataset_values[alias_path] != alias_value:
            raise ValueError(f"protected XFA copy path {alias_path!r} conflicts with a supplied field")
        dataset_values[alias_path] = alias_value
    output.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(dir=output.parent, prefix=f".{output.name}.", suffix=".tmp", delete=False) as temp:
            temp_path = Path(temp.name)
        source = Path(template_path)
        if dataset_values or dataset_repeated_values:
            fill_xfa_values(source, temp_path, dataset_values, pdf_field_names=pdf_field_names,
                            pdf_checkbox_states=pdf_checkbox_states, pdf_checkbox_groups=pdf_checkbox_groups,
                            repeated_values=dataset_repeated_values,
                            pdf_field_path_aliases=sorted(pdf_field_path_aliases))
            source = temp_path
        if acroform_values:
            acro_temp = temp_path if not dataset_values else temp_path.with_name(temp_path.name + ".acroform")
            fill_acroform_values(source, acro_temp, acroform_values, acroform_radio_groups,
                                 acroform_button_states)
            if dataset_values:
                os.replace(acro_temp, temp_path)
        elif not dataset_values and not dataset_repeated_values:
            raise ValueError("no writable fields were selected")
        full_readback = read_form(
            temp_path, database, form_id, edition_id, language,
            artifact_sha256=artifact["sha256"],
        )
        full_fields_by_id = {field["field_id"]: field for field in full_readback["fields"]}
        missing_requested = set(values) - set(full_fields_by_id)
        if missing_requested:
            raise ValueError(
                "filled PDF readback omitted requested fields: "
                + ", ".join(sorted(missing_requested))
            )
        readback_fields = [full_fields_by_id[field_id] for field_id in values]
        if any(
            not (
                field["value"] == validated_values[field["field_id"]]
                and (field["value_status"] == "present"
                     or (validated_values[field["field_id"]] == [] and field["value_status"] == "blank"))
            )
            for field in readback_fields
        ):
            raise ValueError("filled PDF did not match the requested values on readback")
        output_hash = hashlib.sha256(temp_path.read_bytes()).hexdigest()
        os.replace(temp_path, output)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()
    written_ids = set(values)
    omitted_ids = set(full_fields_by_id) - written_ids
    readonly_binding_statuses = {
        "candidate_read_only_calculated", "candidate_read_only_instruction",
        "candidate_read_only_static",
    }
    read_only_ids = {
        field_id for field_id in omitted_ids
        if full_fields_by_id[field_id].get("access") in {"protected", "readOnly"}
        or full_fields_by_id[field_id].get("binding_status") in readonly_binding_statuses
    }
    writable_binding_statuses = {"candidate", "candidate_acroform_only", "candidate_pure_xfa"}
    unsupported_ids = {
        field_id for field_id in omitted_ids - read_only_ids
        if full_fields_by_id[field_id].get("binding_status") not in writable_binding_statuses
    }
    return {
        "contract_version": "1",
        "operation": "fill",
        "status": "written_with_readback",
        "output": str(output),
        "document": {
            "family": artifact["family"], "form_id": form_id,
            "edition_id": edition_id, "language": language,
            "template_sha256": artifact["sha256"],
            "mapping_sha256": mapping_hash, "output_sha256": output_hash,
            "signature_policy": signature_policy,
            "signature_evidence": signature_evidence,
        },
        "written": list(values),
        "readback": {field["field_id"]: field["value"] for field in readback_fields},
        "field_accounting": {
            "written": list(values),
            "omitted": sorted(omitted_ids),
            "rejected": [],
            "unknown": [],
            "read_only": sorted(read_only_ids),
            "unsupported": sorted(unsupported_ids),
            "excluded_controls": sorted(
                item["field_id"] for item in full_readback["excluded_controls"]
            ),
        },
        "appearance_status": "unverified",
        "tax_validation_status": "not_implemented",
    }


def fill_form(
    template_path: Path | str,
    values: Mapping[str, Any],
    output_path: Path | str,
    database: Path | str,
    form_id: str,
    edition_id: str,
    language: str,
    artifact_sha256: str | None = None,
) -> dict[str, Any]:
    """Fill a form and report field-level outcomes for success or rejection."""
    try:
        return _fill_form_impl(
            template_path, values, output_path, database, form_id, edition_id,
            language, artifact_sha256,
        )
    except ValueError as exc:
        message = str(exc)
        unknown_match = re.match(r"unknown field ids: (.+)$", message)
        unknown_ids = unknown_match.group(1).split(", ") if unknown_match else []
        field_match = re.search(r"field ['\"]([^'\"]+)['\"]", message)
        rejected_ids = (
            [field_match.group(1)]
            if not unknown_ids and field_match and isinstance(values, Mapping)
            and field_match.group(1) in values else []
        )
        if unknown_ids or rejected_ids:
            accounting = {
                "written": [], "omitted": [], "rejected": rejected_ids,
                "unknown": unknown_ids,
                "read_only": rejected_ids if "read-only" in message else [],
                "unsupported": rejected_ids if any(
                    cue in message.lower() for cue in ("unsupported", "unmapped", "no verified", "no writable")
                ) else [],
                "excluded_controls": [],
            }
            raise FillValidationError(message, accounting) from exc
        raise
