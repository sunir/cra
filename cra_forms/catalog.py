"""Read normalized form contracts from the SQLite catalog."""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any


def _widget_coordinate_contract(row: Any) -> dict[str, Any]:
    widget = dict(row)
    widget["canonical_coordinate_space"] = "crop_relative_top_left_display_points"
    return widget


def _fill_values_schema(fields: list[dict[str, Any]], form_id: str,
                       edition_id: str, language: str) -> dict[str, Any]:
    """Describe valid JSON value shapes for writable normalized XFA fields."""
    properties: dict[str, dict[str, Any]] = {}
    for field in fields:
        if field.get("access") in {"protected", "readOnly"} or field.get("binding_status") in {
            "candidate_shared_xfa_alias_unwritable",
            "candidate_read_only_instruction",
            "candidate_read_only_calculated",
            "candidate_read_only_static",
        }:
            continue
        value_type = field.get("value_type")
        if value_type == "boolean":
            value_schema: dict[str, Any] = {
                "oneOf": [
                    {"type": "boolean"},
                    {"type": "string", "enum": ["true", "false"]},
                ]
            }
        elif value_type in {"enum", "multi_enum"}:
            if value_type == "multi_enum":
                enum_statuses = {"verified_repeated_checkbox_enum"}
            elif field.get("pdf_match_status") == "verified_checkbox_group":
                enum_statuses = {
                    "mapped_by_xfa_saved_item_order",
                    "verified_pdfjs_rendered_option",
                    "verified_widget_order_label",
                    "verified_repeated_checkbox_enum",
                }
            else:
                enum_statuses = {
                    "mapped_by_xfa_saved_item_order",
                    "verified_pdfjs_rendered_option",
                    "verified_native_pdf_export_order",
                    "mapped_by_official_cra_t4a_box015_code_list",
                }
            selectable = [
                option for option in field.get("options", [])
                if option.get("mapping_status") in enum_statuses
                and not option.get("is_placeholder") and not option.get("is_separator")
            ]
            if not selectable:
                continue
            seen_values: set[str] = set()
            choices = []
            for option in selectable:
                if option["option_value"] in seen_values:
                    continue
                seen_values.add(option["option_value"])
                choices.append({
                    "const": option["option_value"],
                    "title": option.get("option_label") or option["option_value"],
                })
            if value_type == "multi_enum":
                value_schema = {
                    "type": "array", "uniqueItems": True,
                    "items": {"oneOf": choices},
                }
            else:
                value_schema = {"type": "string", "oneOf": choices}
        elif value_type in {"text", "integer", "decimal", "percentage", "date",
                            "month_day", "identifier", "year"}:
            value_schema = {"type": "string"}
            if field.get("max_length") is not None:
                value_schema["maxLength"] = field["max_length"]
            patterns = {
                "integer": r"^[0-9]+$",
                "decimal": r"^-?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)$",
                "percentage": r"^-?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)$",
                "date": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                "month_day": (
                    r"^(?:(?:0[13578]|1[02])(?:0[1-9]|[12][0-9]|3[01])|"
                    r"(?:0[469]|11)(?:0[1-9]|[12][0-9]|30)|"
                    r"02(?:0[1-9]|1[0-9]|2[0-9]))$"
                ),
                "year": r"^[0-9]{4}$",
            }
            if value_type == "text" and field.get("format_picture") == "text{9999}":
                value_schema["pattern"] = r"^[0-9]{4}$"
            elif value_type in patterns:
                value_schema["pattern"] = patterns[value_type]
                if value_type == "date":
                    value_schema["format"] = "date"
        else:
            continue
        identifier_kind = field.get("identifier_kind")
        printed_identifier = field.get("printed_identifier")
        if identifier_kind and printed_identifier:
            title = f"{identifier_kind.replace('_', ' ').title()} {printed_identifier}"
            occurrence = field.get("occurrence", 0)
            if occurrence:
                title += f" (occurrence {occurrence + 1})"
        else:
            title = field["field_id"]
        description = (field.get("description") or "").strip()
        instructions = (field.get("filling_instructions") or "").strip()
        if instructions and instructions not in description:
            description = f"{description}\n\n{instructions}" if description else instructions
        value_schema["title"] = title
        if description:
            value_schema["description"] = description
        properties[field["field_id"]] = value_schema

    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": f"Fill values for {form_id} {edition_id} ({language})",
        "description": (
            "A non-empty partial set of writable normalized XFA field values, "
            "keyed by the field_id values in this contract."
        ),
        "type": "object",
        "minProperties": 1,
        "properties": properties,
        "additionalProperties": False,
    }


def _fill_static_values_schema(candidates: list[dict[str, Any]], form_id: str,
                               edition_id: str, language: str) -> dict[str, Any]:
    """Describe reviewed standard-print field values accepted by fill-static."""
    properties: dict[str, dict[str, Any]] = {}
    numeric_pattern = r"^-?(?:[0-9]+(?:\.[0-9]{1,2})?|\.[0-9]{1,2})$"
    integer_pattern = r"^-?(?:[0-9]+(?:\.0{1,2})?|\.0{1,2})$"
    for field in candidates:
        if field.get("status") != "reviewed_static_mapping":
            continue
        value_type = field.get("value_type")
        if value_type == "text":
            value_schema: dict[str, Any] = {
                "type": "string", "pattern": r"^[^\r\n]*$",
            }
        elif value_type in {"decimal", "percentage"}:
            value_schema = {
                "oneOf": [
                    {"type": "string", "pattern": numeric_pattern},
                    {"type": "integer"},
                ]
            }
        elif value_type == "integer":
            value_schema = {
                "oneOf": [
                    {"type": "string", "pattern": integer_pattern},
                    {"type": "integer"},
                ]
            }
        else:
            continue
        identifier_kind = field.get("identifier_kind")
        printed_identifier = field.get("printed_identifier")
        if identifier_kind and printed_identifier:
            title = f"{identifier_kind.replace('_', ' ').title()} {printed_identifier}"
            if field.get("occurrence", 0):
                title += f" (occurrence {field['occurrence'] + 1})"
        else:
            title = field["field_id"]
        value_schema["title"] = title
        if field.get("description"):
            value_schema["description"] = field["description"]
        properties[field["field_id"]] = value_schema
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": f"Static fill values for {form_id} {edition_id} ({language})",
        "description": (
            "A non-empty partial set of reviewed standard-print field values, "
            "keyed by field_id. Numeric values use strings or JSON integers; "
            "the writer enforces finite values with at most two decimal places."
        ),
        "type": "object",
        "minProperties": 1,
        "properties": properties,
        "additionalProperties": False,
    }


def _field_accounting_reason(name: str | None) -> str:
    if not name:
        return "semantic_mapping_unreviewed"
    instance_free_name = re.sub(r"\[\d+\]", "", name)
    if instance_free_name in {
        "form1.Page1.Border.MiddleFields.AmountEnclosed.AmountEnclosed",
        "form1.Page1.Totals.AmountEnclosed.AmountEnclosed",
    }:
        # These summary PDFs place the control inside a printed CRA-only area.
        # Preserve the raw field evidence without treating it as a taxpayer input.
        return "cra_internal_use_not_taxpayer_input"
    leaf = name.rsplit(".", 1)[-1].split("[", 1)[0]
    if leaf.startswith(("Help", "Guide")):
        return "help_button_not_tax_data"
    if leaf.startswith("ClearData"):
        return "action_button_not_tax_data"
    if leaf.startswith("ValidatePrint"):
        return "validation_print_action_not_tax_data"
    if leaf in {"AddRowA", "RemoveRowA"}:
        return "dynamic_table_row_action_not_tax_data"
    t1135_identity_prefix = "form1.Page1.Pos1_Sub.Section1_Sub."
    if name.startswith(t1135_identity_prefix) and leaf in {
        "BusinessNumber_RC", "Partnership_Number_RZ", "Trust1_T",
        "Trust3_Dash", "Trust5_Dash",
    }:
        return "protected_account_number_format_marker_not_tax_data"
    # Schedule 52 prints the RZ program identifier in a protected field
    # between the business-number and account-suffix inputs. It is a fixed
    # account-number format marker, confirmed in the EN/FR source PDFs.
    if (leaf == "Account_Number_RT"
            and (name.startswith("form1.Page1.") or ".acct_nmbr_inpt" in name
                 or ".Account_Number_EN" in name)):
        return "protected_account_number_format_marker_not_tax_data"
    conditional_code_groups = (
        t1135_identity_prefix
        + "Section1_IndividualCode_Group.IndividualCode_Options",
        t1135_identity_prefix
        + "Section1_PartnershipCode.PartnershipCode_Options",
    )
    if any(name == group or name.startswith(group + ".") for group in conditional_code_groups):
        return "conditional_entity_code_access_unresolved"
    if (leaf in {"Footnote", "Note"} or leaf.startswith(("Footnote_", "Note_", "Note_de_fin", "Note_de_bas"))
            or re.fullmatch(r"Footnote\d+(?:_Number\d+)?", leaf)):
        return "warning_button_not_tax_data"
    if (re.fullmatch(r"Endnote\d+(?:_[A-Za-z0-9]+)?", leaf)
            or re.fullmatch(r"Notes?_de_fin\d+(?:_[A-Za-z0-9]+)?", leaf)):
        return "informational_endnote_not_tax_data"
    if leaf == "Remarque" or re.match(r"^Remarque(?:_|\d)", leaf):
        return "warning_button_not_tax_data"
    # A ``NoteN_txt`` leaf can be an actual typed tax value (for example,
    # Schedule 38 line 190). Only classify the note node itself as a control;
    # text leaves stay in the semantic review queue unless evidence maps them.
    if (re.fullmatch(r"Notes?\d+(?:_\w+)*", leaf)
            or re.fullmatch(r"Notes?\d+(?:and|et)\d+", leaf)) and not leaf.endswith("_txt"):
        return "informational_note_button_not_tax_data"
    if leaf in {"CurrentPage", "PageCount"}:
        return "page_metadata_not_tax_data"
    if leaf in {"Slip1Line0", "Slip1Line1", "Slip2Line2", "Slip3Line3", "Slip1Line4"}:
        return "reference_chart_not_tax_data"
    if name.startswith("form1.designer__stylesheet."):
        return "internal_layout_metadata"
    if leaf.startswith("designer__"):
        return "internal_layout_metadata"
    return "semantic_mapping_unreviewed"


def _pdf_field_accounting_reason(name: str, widget_names: set[str]) -> str:
    """Use a uniquely classified widget child when AcroForm names only its parent."""
    direct_reason = _field_accounting_reason(name)
    if direct_reason != "semantic_mapping_unreviewed":
        return direct_reason
    descendant_names = sorted(
        widget_name for widget_name in widget_names
        if widget_name.startswith(name + ".")
    )
    if not descendant_names:
        return direct_reason
    descendant_reasons = {_field_accounting_reason(widget_name) for widget_name in descendant_names}
    if len(descendant_reasons) == 1:
        child_reason = next(iter(descendant_reasons))
        if child_reason != "semantic_mapping_unreviewed":
            return child_reason
    return direct_reason


def _protected_slip_copy_aliases(
    db: sqlite3.Connection, sha256: str,
) -> list[dict[str, str]]:
    """Find protected printed-copy fields that exactly alias mapped Slip 1 data."""
    pdf_rows = db.execute(
        "SELECT field_name, field_type, flags FROM pdf_fields WHERE sha256=?",
        (sha256,),
    ).fetchall()
    pdf_by_path: dict[str, list[tuple[str, str | None, int | None]]] = {}
    for name, field_type, flags in pdf_rows:
        pdf_by_path.setdefault(re.sub(r"\[\d+\]", "", name), []).append(
            (name, field_type, flags),
        )
    sources = db.execute(
        "SELECT DISTINCT s.field_id, x.template_path, x.input_type, x.control_type, "
        "x.dataset_path_candidate, b.pdf_field_name_candidate "
        "FROM semantic_fields s JOIN field_bindings b ON b.field_id=s.field_id AND b.sha256=? "
        "JOIN xfa_fields x ON x.sha256=b.sha256 AND x.template_path=b.template_path "
        "WHERE x.template_path LIKE 'form1.Page1.Slip1.%' "
        "AND x.dataset_match_status='unique_name_candidate' AND x.bind_match='global' "
        "AND x.dataset_path_candidate IS NOT NULL AND x.access IS NULL "
        "AND b.binding_status IN ('candidate', 'candidate_acroform_only')",
        (sha256,),
    ).fetchall()
    targets = db.execute(
        "SELECT template_path, input_type, control_type, dataset_path_candidate "
        "FROM xfa_fields WHERE sha256=? AND template_path LIKE 'form1.Page1.Slip%.%' "
        "AND access='protected' AND dataset_match_status='unique_name_candidate' "
        "AND bind_match='global' AND dataset_path_candidate IS NOT NULL",
        (sha256,),
    ).fetchall()
    aliases: list[dict[str, str]] = []
    for source_field_id, source_path, input_type, control_type, dataset_path, source_pdf_name in sources:
        source_pdf = pdf_by_path.get(source_path, [])
        if (len(source_pdf) != 1 or source_pdf[0][0] != source_pdf_name
                or source_pdf[0][1] not in {"/Tx", "/Ch", "/Btn"}):
            continue
        matching_targets = [
            (path, raw_type, raw_control, raw_dataset)
            for path, raw_type, raw_control, raw_dataset in targets
            if (re.fullmatch(r"form1\.Page1\.Slip[2-9]\..+", path)
                and (raw_type, raw_control, raw_dataset) == (input_type, control_type, dataset_path))
        ]
        for target_path, _, _, _ in matching_targets:
            target_pdf = pdf_by_path.get(target_path, [])
            if (len(target_pdf) != 1 or target_pdf[0][1] != source_pdf[0][1]
                    or not (int(target_pdf[0][2] or 0) & 1)):
                continue
            aliases.append({
                "template_path": target_path,
                "field_id": source_field_id,
                "source_template_path": source_path,
                "pdf_field_name": target_pdf[0][0],
                "method": "verified_protected_global_slip_copy_alias_v1",
            })
    is_t3 = db.execute(
        "SELECT 1 FROM artifacts a JOIN editions e USING(edition_id) "
        "WHERE a.sha256=? AND e.form_id='T3' LIMIT 1", (sha256,),
    ).fetchone() is not None
    if is_t3:
        # A few T3 printed-copy fields use distinct local XFA nodes instead of
        # the shared dataset paths used by the other protected copies. Accept
        # only the exact, structurally corresponding first/third-copy fields.
        structural_pairs = [
            ("form1.Page1.Slip1.Box14.Box14_T", "form1.Page1.Slip2.Box14.Box14_T"),
            ("form1.Page1.Slip1.Box14.Box14_T", "form1.Page1.Slip3.Box14.Box14_T"),
            ("form1.Page1.Slip1.Boxes.Other.Slip1Box4", "form1.Page1.Slip3.Boxes.Other.Slip3Box4"),
        ]
        for source_path, target_path in structural_pairs:
            source = db.execute(
                "SELECT s.field_id, x.input_type, x.control_type, x.accessible_label, "
                "x.dataset_path_candidate, x.dataset_match_status, x.bind_match, x.access, "
                "b.pdf_field_name_candidate FROM semantic_fields s "
                "JOIN field_bindings b ON b.field_id=s.field_id AND b.sha256=? "
                "JOIN xfa_fields x ON x.sha256=b.sha256 AND x.template_path=b.template_path "
                "WHERE x.template_path=? AND s.form_id='T3' AND x.access IS NULL "
                "AND x.dataset_match_status='unique_name_candidate'",
                (sha256, source_path),
            ).fetchall()
            target = db.execute(
                "SELECT input_type, control_type, accessible_label, access, "
                "dataset_path_candidate, "
                "dataset_match_status FROM xfa_fields WHERE sha256=? AND template_path=?",
                (sha256, target_path),
            ).fetchone()
            source_pdf = pdf_by_path.get(source_path, [])
            target_pdf = pdf_by_path.get(target_path, [])
            if (len(source) != 1 or target is None or len(source_pdf) != 1 or len(target_pdf) != 1):
                continue
            (field_id, value_type, control_type, source_label, source_dataset,
             source_status, source_bind, source_access, source_pdf_name) = source[0]
            target_type, target_control, target_label, target_access, target_dataset, target_status = target
            label_match = False
            if source_path.endswith("Box14.Box14_T"):
                label_match = (
                    source_label in {"T or F.", "T ou F."}
                    and target_label in {"T or F.", "T ou F.", "Box14_T"}
                )
            else:
                source_prefix, target_prefix = (
                    ("Slip 1.", "Slip 3.") if source_label.startswith("Slip 1.")
                    else ("Feuillet 1.", "Feuillet 3.")
                )
                label_match = (
                    source_label.startswith(source_prefix)
                    and source_label.replace(source_prefix, target_prefix, 1) == target_label
                    and "Instance 4." in source_label and "Instance 4." in target_label
                )
            if (
                value_type != target_type or control_type != target_control
                or source_status != "unique_name_candidate" or source_access is not None
                or not source_dataset or not label_match or target_status != "unique_name_candidate"
                or not target_dataset
                or target_access not in {"readOnly", "protected"}
                or source_pdf[0][0] != source_pdf_name or source_pdf[0][1] != target_pdf[0][1]
                or source_pdf[0][1] not in {"/Tx", "/Ch", "/Btn"}
                or not (int(target_pdf[0][2] or 0) & 1)
            ):
                continue
            aliases.append({
                "template_path": target_path,
                "field_id": field_id,
                "source_template_path": source_path,
                "dataset_path_candidate": target_dataset,
                "pdf_field_name": target_pdf[0][0],
                "method": "verified_protected_t3_structural_copy_alias_v1",
            })
    # T4RSP Box 24 is represented by two sibling XFA checkButton instances
    # under one template path. Preserve each choice's protected copy widgets as
    # aliases only when its localized label, saved value, and native appearance
    # state all match the already mapped Slip 1 enum option.
    enum_sources = db.execute(
        "SELECT DISTINCT s.field_id, b.template_path, b.dataset_path_candidate, "
        "o.option_value, o.option_label FROM semantic_fields s "
        "JOIN field_bindings b ON b.field_id=s.field_id AND b.sha256=? "
        "JOIN field_options o ON o.field_id=s.field_id AND o.sha256=b.sha256 "
        "JOIN xfa_fields x ON x.sha256=b.sha256 AND x.template_path=b.template_path "
        "WHERE s.form_id='T4RSP' AND s.printed_identifier='24' AND s.value_type='enum' "
        "AND b.binding_status='candidate' AND b.dataset_match_status='unique_name_candidate' "
        "AND b.pdf_match_status='verified_checkbox_group' "
        "AND x.access IS NULL AND x.bind_match='global' "
        "AND o.mapping_status='mapped_by_xfa_saved_item_order'",
        (sha256,),
    ).fetchall()
    for field_id, source_path, dataset_path, option_value, option_label in enum_sources:
        for (target_path,) in db.execute(
            "SELECT DISTINCT template_path FROM xfa_field_instances WHERE sha256=? "
            "AND template_path LIKE 'form1.Page1.Slip%.Background.Box24.Slip1CheckBox' "
            "AND access='protected' ORDER BY template_path", (sha256,),
        ):
            slip_match = re.search(r"\.Slip(\d+)\.", target_path)
            if slip_match is None or int(slip_match.group(1)) < 2:
                continue
            instances = db.execute(
                "SELECT accessible_label, control_states_json, dataset_path_candidate, "
                "dataset_match_status, bind_match, access FROM xfa_field_instances "
                "WHERE sha256=? AND template_path=? ORDER BY instance_index", (sha256, target_path),
            ).fetchall()
            matching_instances = []
            for instance in instances:
                label, raw_states, target_data_path, data_status, bind_match, access = instance
                try:
                    states = json.loads(raw_states or "[]")
                except (TypeError, json.JSONDecodeError):
                    continue
                if (
                    label and label.casefold().endswith(f"{option_label.casefold()}.")
                    and len(states) == 1 and str(states[0].get("value")) == str(option_value)
                    and target_data_path == dataset_path and data_status == "unique_name_candidate"
                    and bind_match == "global" and access == "protected"
                ):
                    matching_instances.append(instance)
            if len(matching_instances) != 1:
                continue
            target_fields = pdf_by_path.get(target_path, [])
            if len(target_fields) != len(instances) or not target_fields:
                continue
            target_pdf = None
            target_widget_index = None
            for pdf_name, field_type, flags in target_fields:
                if field_type != "/Btn" or not (int(flags or 0) & 1):
                    continue
                widget_rows = db.execute(
                    "SELECT widget_index, appearance_states_json FROM widgets "
                    "WHERE sha256=? AND field_name=? ORDER BY widget_index", (sha256, pdf_name),
                ).fetchall()
                if len(widget_rows) != 1:
                    continue
                try:
                    appearance = json.loads(widget_rows[0][1] or "[]")
                except (TypeError, json.JSONDecodeError):
                    continue
                if f"/{option_value}" in appearance and "/Off" in appearance:
                    if target_pdf is not None:
                        target_pdf = None
                        break
                    target_pdf = pdf_name
                    target_widget_index = widget_rows[0][0]
            if target_pdf is not None:
                aliases.append({
                    "template_path": target_path,
                    "field_id": field_id,
                    "option_value": str(option_value),
                    "source_template_path": source_path,
                    "pdf_field_name": target_pdf,
                    "method": "verified_protected_global_slip_copy_alias_v1",
                })
    return aliases


def _artifact_coverage(db: sqlite3.Connection, sha256: str) -> dict[str, Any]:
    """Account for PDF fields, XFA fields, and widgets without implying readiness."""
    protected_slip_aliases = _protected_slip_copy_aliases(db, sha256)
    protected_slip_pdf_names = {item["pdf_field_name"] for item in protected_slip_aliases}
    widgets = [dict(row) for row in db.execute(
        "SELECT w.widget_index, w.field_name, w.page_index, "
        "EXISTS(SELECT 1 FROM field_binding_widgets bw JOIN field_bindings b "
        "USING(field_id, sha256) WHERE bw.sha256=w.sha256 AND bw.widget_index=w.widget_index "
        "AND b.binding_status IN ('candidate', 'candidate_acroform_only', 'candidate_pure_xfa', 'candidate_read_only_instruction', 'candidate_read_only_calculated', 'candidate_read_only_static', 'candidate_shared_xfa_alias_unwritable')) AS normalized "
        "FROM widgets w WHERE w.sha256=? ORDER BY w.page_index, w.widget_index", (sha256,)
    )]
    page_rows = [dict(row) for row in db.execute(
        "SELECT page_index FROM pages WHERE sha256=? ORDER BY page_index", (sha256,)
    )]
    gifi_widgets = {
        row[0] for row in db.execute(
            "SELECT code_widget_index FROM gifi_row_slots WHERE sha256=? AND code_widget_index IS NOT NULL "
            "UNION SELECT amount_widget_index FROM gifi_row_slots WHERE sha256=?",
            (sha256, sha256),
        )
    }
    pages = []
    for page in page_rows:
        page_widgets = [item for item in widgets if item["page_index"] == page["page_index"]]
        unresolved_names = sorted({item["field_name"] for item in page_widgets
                                   if not item["normalized"] and item["field_name"]})
        unclassified_widget_names = sorted({
            item["field_name"] for item in page_widgets
            if not item["normalized"]
            and item["field_name"] not in protected_slip_pdf_names
            and _field_accounting_reason(item["field_name"]) == "semantic_mapping_unreviewed"
        })
        pages.append({
            "page_index": page["page_index"],
            "widget_count": len(page_widgets),
            "normalized_widget_count": sum(bool(item["normalized"]) for item in page_widgets),
            "gifi_layout_widget_count": sum(item["widget_index"] in gifi_widgets for item in page_widgets),
            "unmapped_widget_count": sum(not bool(item["normalized"]) for item in page_widgets),
            "unclassified_widget_count": sum(
                not bool(item["normalized"])
                and item["field_name"] not in protected_slip_pdf_names
                and _field_accounting_reason(item["field_name"]) == "semantic_mapping_unreviewed"
                for item in page_widgets
            ),
            "unmapped_field_names": unresolved_names,
            "unclassified_widget_names": unclassified_widget_names,
        })
    pdf_fields = {row["field_name"]: row["field_type"] for row in db.execute(
        "SELECT field_name, field_type FROM pdf_fields WHERE sha256=?", (sha256,)
    )}
    normalized_pdf_names = {row[0] for row in db.execute(
        "SELECT DISTINCT pdf_field_name_candidate FROM field_bindings "
        "WHERE sha256=? AND binding_status IN ('candidate', 'candidate_acroform_only', 'candidate_pure_xfa', 'candidate_read_only_instruction', 'candidate_read_only_calculated', 'candidate_read_only_static', 'candidate_shared_xfa_alias_unwritable') "
        "AND pdf_field_name_candidate IS NOT NULL", (sha256,)
    )}
    # AcroForm choice options can be separate PDF leaf fields even when the
    # semantic enum is bound to their shared XFA parent. Account for those
    # leaves through the verified widget-to-enum relationship rather than
    # treating each option as an unmapped tax-data field.
    choice_option_pdf_names = {row[0] for row in db.execute(
        "SELECT DISTINCT w.field_name FROM widgets w "
        "JOIN field_binding_widgets bw USING(sha256, widget_index) "
        "JOIN field_bindings b USING(sha256, field_id) "
        "JOIN semantic_fields s USING(field_id) "
        "WHERE w.sha256=? AND w.field_name IS NOT NULL AND s.value_type IN ('enum', 'multi_enum') "
        "AND b.binding_status IN ('candidate', 'candidate_acroform_only', 'candidate_pure_xfa', "
        "'candidate_read_only_instruction', 'candidate_read_only_calculated', 'candidate_read_only_static', 'candidate_shared_xfa_alias_unwritable')",
        (sha256,),
    )}
    interactive_pdf_names = {name for name, field_type in pdf_fields.items() if field_type is not None}
    unmapped_pdf_names = sorted(interactive_pdf_names - normalized_pdf_names)
    widget_names = {item["field_name"] for item in widgets if item["field_name"]}
    unmapped_pdf_fields = [
        {
            "field_name": name,
            "field_type": pdf_fields[name],
            "status": (
            "choice_option_child_of_mapped_enum"
                if name in choice_option_pdf_names else
                "protected_duplicate_slip_copy" if name in protected_slip_pdf_names else
                _pdf_field_accounting_reason(name, widget_names)
            ),
        }
        for name in unmapped_pdf_names
    ]
    xfa_count = db.execute(
        "SELECT count(*) FROM xfa_fields WHERE sha256=? "
        "AND (control_type IS NULL OR control_type!='exclusiveGroup')", (sha256,)
    ).fetchone()[0]
    normalized_xfa_paths = {row[0] for row in db.execute(
        "SELECT template_path FROM field_bindings WHERE sha256=? "
        "AND binding_status IN ('candidate', 'candidate_acroform_only', 'candidate_pure_xfa', 'candidate_read_only_instruction', 'candidate_read_only_calculated', 'candidate_read_only_static', 'candidate_shared_xfa_alias_unwritable')", (sha256,)
    )}
    unresolved_xfa_fields = [{
        "template_path": row[0], "field_name": row[1], "input_type": row[2],
        "printed_identifier": row[3], "identifier_kind": row[4],
        "status": (
            "explicit_no_bind_semantic_candidate"
            if row[5] == "candidate_unbound_xfa"
            else _field_accounting_reason(row[0])
        ),
    } for row in db.execute(
        "SELECT x.template_path, x.field_name, x.input_type, x.printed_identifier, "
        "x.identifier_kind, b.binding_status "
        "FROM xfa_fields x LEFT JOIN field_bindings b "
        "ON b.sha256=x.sha256 AND b.template_path=x.template_path "
        "WHERE x.sha256=? AND (b.field_id IS NULL OR b.binding_status NOT IN ('candidate', 'candidate_acroform_only', 'candidate_pure_xfa', 'candidate_read_only_instruction', 'candidate_read_only_calculated', 'candidate_read_only_static', 'candidate_shared_xfa_alias_unwritable')) "
        "AND NOT (x.control_type='checkButton' AND EXISTS ("
        "SELECT 1 FROM xfa_fields g JOIN field_bindings gb "
        "ON gb.sha256=g.sha256 AND gb.template_path=g.template_path "
        "WHERE g.sha256=x.sha256 AND g.control_type='exclusiveGroup' "
        "AND substr(x.template_path, 1, length(g.template_path)+1)=g.template_path||'.' "
        "AND gb.binding_status IN ('candidate', 'candidate_acroform_only', 'candidate_pure_xfa', 'candidate_read_only_instruction', 'candidate_read_only_calculated', 'candidate_read_only_static', 'candidate_shared_xfa_alias_unwritable'))) "
        "ORDER BY x.template_path", (sha256,),
    )]
    unresolved_xfa_paths = [item["template_path"] for item in unresolved_xfa_fields]
    grouped_child_paths = {row[0] for row in db.execute(
        "SELECT c.template_path FROM xfa_fields c WHERE c.sha256=? AND c.control_type='checkButton' "
        "AND EXISTS (SELECT 1 FROM xfa_fields g JOIN field_bindings gb "
        "ON gb.sha256=g.sha256 AND gb.template_path=g.template_path "
        "WHERE g.sha256=c.sha256 AND g.control_type='exclusiveGroup' "
        "AND substr(c.template_path, 1, length(g.template_path)+1)=g.template_path||'.' "
        "AND gb.binding_status IN ('candidate', 'candidate_acroform_only', 'candidate_pure_xfa', 'candidate_read_only_instruction', 'candidate_read_only_calculated', 'candidate_read_only_static', 'candidate_shared_xfa_alias_unwritable'))", (sha256,),
    )}
    # Some AcroForm-only enums are normalized from XFA option child nodes even
    # though XFA has no exclusiveGroup parent. Count those verified children as
    # accounted by the enum instead of reporting them as unresolved tax fields.
    option_child_paths: set[str] = set()
    option_groups = db.execute(
        "SELECT o.template_path, count(DISTINCT o.option_index) "
        "FROM field_options o JOIN semantic_fields s USING(field_id) "
        "WHERE o.sha256=? AND s.value_type='enum' "
        "AND o.mapping_status IN ('verified_repeated_checkbox_enum', 'verified_widget_order_label') "
        "GROUP BY o.template_path",
        (sha256,),
    ).fetchall()
    check_button_paths = [row[0] for row in db.execute(
        "SELECT template_path FROM xfa_fields WHERE sha256=? AND control_type='checkButton'",
        (sha256,),
    )]
    for option_source_path, option_count in option_groups:
        source_match = re.fullmatch(r"(.+)\.Option\d+", option_source_path)
        if source_match is None:
            continue
        option_root = source_match.group(1)
        prefix = f"{option_root}.Option"
        children = {
            path for path in check_button_paths
            if path.startswith(prefix) and path[len(prefix):].isdigit()
        }
        if len(children) == option_count:
            option_child_paths.update(children)
    grouped_child_paths.update(option_child_paths)
    if option_child_paths:
        unresolved_xfa_fields = [
            item for item in unresolved_xfa_fields
            if item["template_path"] not in option_child_paths
        ]
        unresolved_xfa_paths = [item["template_path"] for item in unresolved_xfa_fields]
    accounted_xfa_aliases: list[dict[str, str]] = list(protected_slip_aliases)
    # A localized, explicit option label and its saved checkbox state can show
    # that another global XFA instance is the same choice already represented
    # by a verified AcroForm enum. Account for that XFA instance as an alias,
    # while retaining its evidence in the coverage report.
    enum_sources = db.execute(
        "SELECT DISTINCT s.field_id, s.printed_identifier, s.identifier_kind, "
        "b.template_path, o.option_value FROM semantic_fields s "
        "JOIN field_bindings b USING(field_id) "
        "JOIN field_options o ON o.field_id=s.field_id AND o.sha256=b.sha256 "
        "WHERE b.sha256=? AND s.value_type='enum' "
        "AND b.binding_status='candidate_acroform_only' "
        "AND b.pdf_match_status='verified_checkbox_group' "
        "AND o.mapping_status='verified_widget_order_label'",
        (sha256,),
    ).fetchall()
    for item in list(unresolved_xfa_fields):
        if item["field_name"] != "CheckBox":
            continue
        raw_alias = db.execute(
            "SELECT x.input_type, x.control_type, x.printed_identifier, x.identifier_kind, "
            "x.accessible_label, x.control_states_json, x.bind_match, x.dataset_match_status "
            "FROM xfa_fields x WHERE x.sha256=? AND x.template_path=?",
            (sha256, item["template_path"]),
        ).fetchone()
        if raw_alias is None or raw_alias[0:4] != ("boolean", "checkButton", item["printed_identifier"], item["identifier_kind"]):
            continue
        if raw_alias[6:8] != ("global", "ambiguous_template_instances"):
            continue
        label_match = re.search(r"(?:Box|Case)\s*0*(\d{1,2})\b", raw_alias[4] or "", re.IGNORECASE)
        states = json.loads(raw_alias[5] or "[]")
        if label_match is None or len(states) != 1:
            continue
        matching_sources = [source for source in enum_sources
                            if source[1:3] == (raw_alias[2], raw_alias[3])
                            and source[4].lstrip("0") == label_match.group(1).lstrip("0")
                            and source[3].rsplit(".", 1)[-1] == item["field_name"]
                            and str(states[0].get("value", "")).lstrip("0") == source[4].lstrip("0")]
        if len(matching_sources) != 1:
            continue
        source = matching_sources[0]
        accounted_xfa_aliases.append({
            "template_path": item["template_path"],
            "field_id": source[0],
            "option_value": source[4],
            "source_template_path": source[3],
            "method": "verified_global_checkbox_enum_option_alias_v1",
        })
    accounted_xfa_alias_paths = {item["template_path"] for item in accounted_xfa_aliases}
    if accounted_xfa_alias_paths:
        grouped_child_paths.update(accounted_xfa_alias_paths)
        unresolved_xfa_fields = [
            item for item in unresolved_xfa_fields
            if item["template_path"] not in accounted_xfa_alias_paths
        ]
        unresolved_xfa_paths = [item["template_path"] for item in unresolved_xfa_fields]
    all_xfa_paths = {row[0] for row in db.execute(
        "SELECT template_path FROM xfa_fields WHERE sha256=? AND (control_type IS NULL OR control_type!='exclusiveGroup')",
        (sha256,),
    )}
    normalized_xfa_paths.intersection_update(all_xfa_paths)
    xfa_accounted_paths = normalized_xfa_paths | grouped_child_paths | set(unresolved_xfa_paths)
    unclassified_pdf_fields = sum(
        item["status"] == "semantic_mapping_unreviewed" for item in unmapped_pdf_fields
    )
    unclassified_xfa_fields = sum(
        item["status"] == "semantic_mapping_unreviewed" for item in unresolved_xfa_fields
    )
    rendered_geometry = db.execute(
        "SELECT count(*), count(DISTINCT template_path), count(DISTINCT page_index) "
        "FROM xfa_rendered_geometry WHERE sha256=?", (sha256,),
    ).fetchone()
    accounting_complete = (
        len(interactive_pdf_names & normalized_pdf_names) + len(unmapped_pdf_fields) == len(interactive_pdf_names)
        and xfa_accounted_paths == all_xfa_paths
        and all(not page["unclassified_widget_names"] for page in pages)
    )
    return {
        "status": "complete_widget_accounting" if all(page["unmapped_widget_count"] == 0 for page in pages) else "partial_review_required",
        "accounting_status": "complete" if accounting_complete else "partial",
        "semantic_coverage_status": "complete" if not (unclassified_pdf_fields or unclassified_xfa_fields) else "partial_review_required",
        "counts": {
            "pages": len(pages),
            "pdf_fields": len(pdf_fields),
            "nonterminal_pdf_fields": len(pdf_fields) - len(interactive_pdf_names),
            "interactive_pdf_fields": len(interactive_pdf_names),
            "normalized_pdf_fields": len(interactive_pdf_names & normalized_pdf_names),
            "unmapped_pdf_fields": len(unmapped_pdf_names),
            "xfa_fields": xfa_count,
            "normalized_xfa_fields": len(normalized_xfa_paths),
            "unresolved_xfa_fields": len(unresolved_xfa_paths),
            "widgets": len(widgets),
            "normalized_widgets": sum(bool(item["normalized"]) for item in widgets),
            "unmapped_widgets": sum(not bool(item["normalized"]) for item in widgets),
            "accounted_widgets": sum(bool(item["normalized"]) for item in widgets) + sum(
                1 for item in widgets if not item["normalized"]
            and (item["field_name"] in protected_slip_pdf_names
                 or _field_accounting_reason(item["field_name"]) != "semantic_mapping_unreviewed")
            ),
            "unclassified_widgets": sum(page["unclassified_widget_count"] for page in pages),
            "unclassified_pdf_fields": unclassified_pdf_fields,
            "gifi_layout_widgets": len(gifi_widgets),
            "accounted_xfa_fields": len(xfa_accounted_paths),
            "unclassified_xfa_fields": unclassified_xfa_fields,
            "xfa_rendered_geometry_records": rendered_geometry[0],
            "xfa_fields_with_rendered_geometry": rendered_geometry[1],
            "xfa_virtual_pages_with_rendered_geometry": rendered_geometry[2],
        },
        "pages": pages,
        "unmapped_pdf_fields": unmapped_pdf_fields,
        "accounted_xfa_aliases": accounted_xfa_aliases,
        "unresolved_xfa_fields": unresolved_xfa_fields,
        "unresolved_xfa_template_paths": unresolved_xfa_paths,
    }


def describe_form(
    database_path: Path | str,
    form_id: str,
    language: str,
    edition_id: str | None = None,
    include_text_spans: bool = False,
    include_vector_items: bool = False,
) -> dict[str, Any]:
    """Return a JSON-serializable, source-linked form contract."""
    with sqlite3.connect(database_path) as db:
        db.row_factory = sqlite3.Row
        artifact_columns = {row[1] for row in db.execute("PRAGMA table_info(artifacts)")}
        has_resource_kind = "resource_kind" in artifact_columns
        signature_status_expression = (
            "a.signature_status" if "signature_status" in artifact_columns else "'not_assessed'"
        )
        signature_evidence_expression = (
            "a.signature_evidence_json" if "signature_evidence_json" in artifact_columns else "'[]'"
        )
        option_columns = {row[1] for row in db.execute("PRAGMA table_info(field_options)")}
        option_export_column = "pdf_export_value" if "pdf_export_value" in option_columns else "NULL AS pdf_export_value"
        has_text_spans = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='page_text_spans'"
        ).fetchone() is not None
        has_vector_items = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='page_vector_items'"
        ).fetchone() is not None
        has_mapping_overrides = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='mapping_overrides'"
        ).fetchone() is not None
        form = db.execute(
            "SELECT form_id, family, role FROM forms WHERE form_id=?", (form_id,)
        ).fetchone()
        if form is None:
            raise ValueError(f"unknown form_id: {form_id}")
        localization = db.execute(
            "SELECT language, title, purpose, purpose_status, landing_url FROM form_localizations "
            "WHERE form_id=? AND language=?",
            (form_id, language),
        ).fetchone()
        if localization is None:
            raise ValueError(f"form {form_id} has no {language} localization")
        localization_sources = []
        has_localization_sources = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='form_localization_sources'"
        ).fetchone()
        if has_localization_sources:
            localization_sources = [dict(row) for row in db.execute(
                "SELECT metadata_key, source_url, source_sha256, source_text, extraction_method, review_status "
                "FROM form_localization_sources WHERE form_id=? AND language=? ORDER BY metadata_key, source_url",
                (form_id, language),
            )]
        query = "SELECT edition_id, applicability, published_date FROM editions WHERE form_id=?"
        params: list[str] = [form_id]
        if edition_id:
            query += " AND edition_id=?"
            params.append(edition_id)
        query += " ORDER BY edition_id"
        editions = db.execute(query, params).fetchall()
        if not editions:
            raise ValueError(f"form {form_id} has no matching edition")

        edition_localizations: dict[str, dict[str, Any]] = {}
        edition_localization_sources: dict[str, list[dict[str, Any]]] = {}
        for selected_edition in editions:
            selected_id = selected_edition["edition_id"]
            localized = db.execute(
                "SELECT language, title, purpose, purpose_status, landing_url "
                "FROM edition_localizations WHERE edition_id=? AND language=?",
                (selected_id, language),
            ).fetchone()
            if localized is not None:
                edition_localizations[selected_id] = dict(localized)
                edition_localization_sources[selected_id] = [dict(row) for row in db.execute(
                    "SELECT metadata_key, source_url, source_sha256, source_text, extraction_method, review_status "
                    "FROM edition_localization_sources WHERE edition_id=? AND language=? "
                    "ORDER BY metadata_key, source_url",
                    (selected_id, language),
                )]
        if edition_id and edition_id in edition_localizations:
            # Keep the v1 top-level shape while making an explicitly selected
            # edition resolve to its own metadata and source evidence.
            localization = edition_localizations[edition_id]
            localization_sources = edition_localization_sources[edition_id]

        artifacts: list[dict[str, Any]] = []
        semantic_fields: list[dict[str, Any]] = []
        gifi_codes: list[dict[str, Any]] = []
        dependencies: list[dict[str, Any]] = []
        rules: list[dict[str, Any]] = []
        guide_sources: list[dict[str, Any]] = []
        for edition in editions:
            edition_gifi_codes = [dict(row) for row in db.execute(
                "SELECT d.gifi_code, d.section_key, d.required_on_schedule, d.required_by_guide, d.list_scope, "
                "d.review_status, d.extraction_method, ? AS language, "
                "COALESCE(gl.description, l.description) AS description, l.description AS printed_schedule_description, "
                "gl.detail_text, "
                "CASE WHEN gl.guide_source_id IS NOT NULL THEN gs.sha256 ELSE l.sha256 END AS source_sha256, "
                "CASE WHEN gl.guide_source_id IS NOT NULL THEN NULL ELSE l.source_page_index END AS source_page_index, "
                "COALESCE(gl.localization_status, l.localization_status) AS localization_status, "
                "gl.guide_source_id, gl.section_keys_json "
                "FROM gifi_code_definitions d "
                "LEFT JOIN gifi_code_localizations l ON l.edition_id=d.edition_id AND l.gifi_code=d.gifi_code AND l.language=? "
                "LEFT JOIN gifi_code_guide_localizations gl ON gl.edition_id=d.edition_id AND gl.gifi_code=d.gifi_code "
                "AND gl.language=? AND gl.guide_source_id=(SELECT guide_source_id FROM guide_sources "
                "WHERE consumer_form_id=? AND consumer_edition_id=d.edition_id AND guide_form_id='RC4088' "
                "AND language=? ORDER BY acquired_at DESC, sha256 DESC LIMIT 1) "
                "LEFT JOIN guide_sources gs ON gs.guide_source_id=gl.guide_source_id "
                "WHERE d.edition_id=? AND (gl.guide_source_id IS NOT NULL OR l.sha256 IS NOT NULL) "
                "ORDER BY CAST(d.gifi_code AS INTEGER)",
                (language, language, language, form_id, language, edition["edition_id"]),
            )]
            for code in edition_gifi_codes:
                code["section_keys"] = json.loads(
                    code.pop("section_keys_json") or json.dumps([code["section_key"]])
                )
            gifi_codes.extend(edition_gifi_codes)
            gifi_codes_by_id = {row["gifi_code"]: row for row in edition_gifi_codes}
            resource_kind_expression = "a.resource_kind" if has_resource_kind else "'fillable_pdf_candidate'"
            text_span_count_expression = (
                "(SELECT count(*) FROM page_text_spans ts WHERE ts.sha256=a.sha256)"
                if has_text_spans else "0"
            )
            vector_item_count_expression = (
                "(SELECT count(*) FROM page_vector_items vi WHERE vi.sha256=a.sha256)"
                if has_vector_items else "0"
            )
            artifact_rows = db.execute(
                "SELECT a.sha256, a.source_url, a.language, a.byte_size, a.media_type, "
                f"{resource_kind_expression} AS resource_kind, a.has_xfa, a.page_count, a.field_count, a.widget_count, "
                f"{signature_status_expression} AS signature_status, "
                f"{signature_evidence_expression} AS signature_evidence_json, "
                f"{text_span_count_expression} AS text_span_count, "
                f"{vector_item_count_expression} AS vector_item_count "
                "FROM artifacts a WHERE a.edition_id=? AND a.language=? ORDER BY a.sha256",
                (edition["edition_id"], language),
            ).fetchall()
            for raw_source in db.execute(
                "SELECT guide_source_id, guide_form_id, guide_edition, language, title, landing_url, "
                "source_url, sha256, byte_size, media_type, storage_path, acquired_at, extraction_status "
                "FROM guide_sources WHERE consumer_form_id=? AND consumer_edition_id=? AND language=? "
                "ORDER BY guide_form_id, guide_edition, sha256",
                (form_id, edition["edition_id"], language),
            ):
                source = dict(raw_source)
                sections = []
                for raw_section in db.execute(
                    "SELECT section_index, heading, section_text, printed_identifiers_json, "
                    "extraction_method, review_status, logic_status FROM guide_sections "
                    "WHERE guide_source_id=? ORDER BY section_index",
                    (source["guide_source_id"],),
                ):
                    section = dict(raw_section)
                    section["printed_identifiers"] = json.loads(section.pop("printed_identifiers_json"))
                    section["field_targets"] = [dict(target) for target in db.execute(
                        "SELECT t.field_id, t.identifier_kind, t.printed_identifier, t.relationship, "
                        "t.resolution_status, s.value_type, s.normalization_status "
                        "FROM guide_section_field_targets t LEFT JOIN semantic_fields s USING(field_id) "
                        "WHERE t.guide_source_id=? AND t.section_index=? "
                        "ORDER BY t.identifier_kind, t.printed_identifier",
                        (source["guide_source_id"], section["section_index"]),
                    )]
                    sections.append(section)
                source["sections"] = sections
                guide_sources.append(source)
            for artifact in artifact_rows:
                digest = artifact["sha256"]
                fields = db.execute(
                    "SELECT template_path, field_name, input_type, control_type, format_picture, printed_identifier, "
                    "identifier_kind, accessible_label, accessible_label_method, fill_instruction_candidate, "
                    "instruction_extraction_method, max_length, control_states_json, bind_match, bind_ref, "
                    "dataset_path_candidate, dataset_match_status, access "
                    "FROM xfa_fields WHERE sha256=? ORDER BY template_path",
                    (digest,),
                ).fetchall()
                static_field_candidates = [dict(row) for row in db.execute(
                    "SELECT field_id, page_index, identifier_kind, printed_identifier, occurrence, "
                    "value_type, description, x0, y0, x1, y1, decimal_divider_x, label_x0, label_y0, label_x1, label_y1, "
                    "coordinate_space, extraction_method, evidence_json, status "
                    "FROM static_field_candidates WHERE sha256=? ORDER BY field_id",
                    (digest,),
                )] if db.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='static_field_candidates'"
                ).fetchone() else []
                for candidate in static_field_candidates:
                    candidate["evidence"] = json.loads(candidate.pop("evidence_json") or "{}")
                static_field_references = [dict(row) for row in db.execute(
                    "SELECT source_field_id, target_form_id, target_identifier, target_identifier_kind, "
                    "language, relationship, evidence_text FROM static_field_references "
                    "WHERE sha256=? ORDER BY source_field_id, target_form_id, target_identifier",
                    (digest,),
                )] if db.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='static_field_references'"
                ).fetchone() else []
                field_details = []
                for raw_field in fields:
                    item = dict(raw_field)
                    item["control_states"] = json.loads(item.pop("control_states_json") or "[]")
                    instances = [dict(instance) for instance in db.execute(
                        "SELECT instance_index, field_name, input_type, control_type, format_picture, "
                        "printed_identifier, identifier_kind, accessible_label, accessible_label_method, fill_instruction_candidate, "
                        "instruction_extraction_method, max_length, control_states_json, bind_match, bind_ref, "
                        "dataset_path_candidate, dataset_match_status, access "
                        "FROM xfa_field_instances WHERE sha256=? AND template_path=? ORDER BY instance_index",
                        (digest, raw_field["template_path"]),
                    )]
                    for instance in instances:
                        instance["control_states"] = json.loads(instance.pop("control_states_json") or "[]")
                    item["instances"] = instances
                    item["rendered_geometry"] = [dict(geometry) for geometry in db.execute(
                        "SELECT instance_index, renderer, renderer_version, page_index, x0, y0, x1, y1, "
                        "page_width_points, page_height_points, coordinate_space, "
                        "css_pixels_per_pdf_point, pdfjs_field_id, extraction_method "
                        "FROM xfa_rendered_geometry WHERE sha256=? AND template_path=? "
                        "ORDER BY instance_index, renderer, renderer_version",
                        (digest, raw_field["template_path"]),
                    )]
                    item["options"] = [dict(option) for option in db.execute(
                        "SELECT option_index, option_value, option_label, is_placeholder, "
                        f"is_separator, mapping_status, extraction_method, {option_export_column} "
                        "FROM field_options WHERE sha256=? AND template_path=? ORDER BY option_index",
                        (digest, raw_field["template_path"]),
                    )]
                    field_details.append(item)
                raw_fields = db.execute(
                    "SELECT field_name, field_type, flags, raw_value, options_json "
                    "FROM pdf_fields WHERE sha256=? ORDER BY field_name",
                    (digest,),
                ).fetchall()
                page_span_count_expression = (
                    "(SELECT count(*) FROM page_text_spans ts WHERE ts.sha256=pages.sha256 "
                    "AND ts.page_index=pages.page_index)" if has_text_spans else "0"
                )
                page_vector_count_expression = (
                    "(SELECT count(*) FROM page_vector_items vi WHERE vi.sha256=pages.sha256 "
                    "AND vi.page_index=pages.page_index)" if has_vector_items else "0"
                )
                pages = db.execute(
                    "SELECT page_index, width, height, rotation, media_x0, media_y0, media_x1, media_y1, "
                    "crop_x0, crop_y0, crop_x1, crop_y1, text_status, "
                    f"{page_span_count_expression} AS text_span_count, "
                    f"{page_vector_count_expression} AS vector_item_count "
                    "FROM pages WHERE sha256=? ORDER BY page_index",
                    (digest,),
                ).fetchall()
                text_spans_by_page: dict[int, list[dict[str, Any]]] = {}
                if include_text_spans and has_text_spans:
                    for raw_span in db.execute(
                        "SELECT page_index, span_index, x0, y0, x1, y1, text, font, font_size, "
                        "font_flags, color, coordinate_space, extraction_method "
                        "FROM page_text_spans WHERE sha256=? ORDER BY page_index, span_index",
                        (digest,),
                    ):
                        span = dict(raw_span)
                        text_spans_by_page.setdefault(span.pop("page_index"), []).append(span)
                vector_items_by_page: dict[int, list[dict[str, Any]]] = {}
                if include_vector_items and has_vector_items:
                    for raw_item in db.execute(
                        "SELECT page_index, drawing_index, item_index, item_type, x0, y0, x1, y1, "
                        "stroke_json, fill_json, stroke_width, coordinate_space, extraction_method "
                        "FROM page_vector_items WHERE sha256=? ORDER BY page_index, drawing_index, item_index",
                        (digest,),
                    ):
                        item = dict(raw_item)
                        item["stroke"] = json.loads(item.pop("stroke_json") or "null")
                        item["fill"] = json.loads(item.pop("fill_json") or "null")
                        vector_items_by_page.setdefault(item.pop("page_index"), []).append(item)
                widgets = db.execute(
                    "SELECT widget_index, field_name, field_type, page_index, x0, y0, x1, y1, "
                    "coordinate_space, canonical_x0, canonical_y0, canonical_x1, canonical_y1, "
                    "export_state, appearance_states_json FROM widgets WHERE sha256=? ORDER BY widget_index",
                    (digest,),
                ).fetchall()
                gifi_row_slots = []
                for slot in db.execute(
                    "SELECT section_key, row_number, code_template_path, amount_template_path, "
                    "fixed_gifi_code, code_value_type, amount_value_type, code_widget_index, "
                    "amount_widget_index, binding_status, extraction_method "
                    "FROM gifi_row_slots WHERE sha256=? ORDER BY section_key, row_number",
                    (digest,),
                ):
                    item = dict(slot)
                    item["code_reference"] = {
                        "collection": "gifi_codes",
                        "key": "gifi_code",
                        "edition_id": edition["edition_id"],
                        "language": language,
                        "list_scope": next((
                            code["list_scope"] for code in edition_gifi_codes
                            if code["list_scope"] == "full_rc4088_appendix_a"
                        ), next((code["list_scope"] for code in edition_gifi_codes), None)),
                        "unknown_code_policy": "preserve_as_unmatched",
                    }
                    item["fixed_code_definition"] = (
                        gifi_codes_by_id.get(slot["fixed_gifi_code"])
                        if slot["fixed_gifi_code"] is not None else None
                    )
                    item["code_widget"] = None if slot["code_widget_index"] is None else _widget_coordinate_contract(db.execute(
                        "SELECT widget_index, page_index, x0, y0, x1, y1, coordinate_space, "
                        "canonical_x0, canonical_y0, canonical_x1, canonical_y1 "
                        "FROM widgets WHERE sha256=? AND widget_index=?",
                        (digest, slot["code_widget_index"]),
                    ).fetchone())
                    item["amount_widget"] = _widget_coordinate_contract(db.execute(
                        "SELECT widget_index, page_index, x0, y0, x1, y1, coordinate_space, "
                        "canonical_x0, canonical_y0, canonical_x1, canonical_y1 "
                        "FROM widgets WHERE sha256=? AND widget_index=?",
                        (digest, slot["amount_widget_index"]),
                    ).fetchone())
                    gifi_row_slots.append(item)
                dependencies.extend(dict(row) for row in db.execute(
                    "SELECT d.target_form_id, d.target_form_id_candidate, d.relationship, d.logic_status, "
                    "d.resolution_status, d.language, d.source_sha256, d.source_page_index, "
                    "d.evidence_text, d.extraction_method, l.title AS target_title "
                    "FROM document_dependencies d LEFT JOIN form_localizations l "
                    "ON l.form_id=d.target_form_id AND l.language=d.language "
                    "WHERE d.source_sha256=? ORDER BY d.source_page_index, d.target_form_id_candidate",
                    (digest,),
                ))
                for rule in db.execute(
                    "SELECT r.rule_id, r.rule_kind, r.logic_status, r.extraction_method, l.evidence_json, "
                    "l.language, l.source_page_index, l.source_template_path, l.rule_text, l.condition_text, "
                    "l.localization_status, l.guide_source_id "
                    "FROM rules r JOIN rule_localizations l USING(rule_id) "
                    "WHERE r.form_id=? AND r.edition_id=? AND l.sha256=? AND l.language=? "
                    "ORDER BY r.rule_id",
                    (form_id, edition["edition_id"], digest, language),
                ):
                    item = dict(rule)
                    item["evidence"] = json.loads(item.pop("evidence_json") or "{}")
                    item["inputs"] = [dict(row) for row in db.execute(
                        "SELECT i.field_id, i.source_sha256, e.form_id AS source_form_id, "
                        "e.edition_id AS source_edition_id, a.language AS source_language, "
                        "i.source_template_path, i.identifier_kind, i.printed_identifier, "
                        "i.relationship, s.value_type, "
                        "l.description AS source_description "
                        "FROM rule_field_inputs i LEFT JOIN semantic_fields s USING(field_id) "
                        "LEFT JOIN field_localizations l ON l.field_id=i.field_id "
                        "AND l.language=? AND l.sha256=i.source_sha256 "
                        "JOIN artifacts a ON a.sha256=i.source_sha256 "
                        "JOIN editions e ON e.edition_id=a.edition_id "
                        "WHERE i.rule_id=? AND a.language=? "
                        "ORDER BY e.form_id, i.identifier_kind, i.printed_identifier",
                        (language, rule["rule_id"], language),
                    )]
                    if item.get("guide_source_id"):
                        source = db.execute(
                            "SELECT guide_form_id, guide_edition, title, landing_url, source_url, sha256 "
                            "FROM guide_sources WHERE guide_source_id=?", (item["guide_source_id"],)
                        ).fetchone()
                        item["guide_source"] = dict(source) if source else None
                    item["targets"] = [dict(row) for row in db.execute(
                        "SELECT t.target_form_id, t.target_form_id_candidate, t.relationship, "
                        "t.resolution_status, f.title AS target_title "
                        "FROM rule_targets t LEFT JOIN form_localizations f "
                        "ON f.form_id=t.target_form_id AND f.language=? "
                        "WHERE t.rule_id=? ORDER BY t.target_form_id_candidate",
                        (language, rule["rule_id"]),
                    )]
                    item["field_targets"] = [dict(row) for row in db.execute(
                        "SELECT t.field_id, t.target_sha256, t.target_template_path, t.identifier_kind, "
                        "t.printed_identifier, t.relationship, f.normalization_status, "
                        "l.description AS target_description "
                        "FROM rule_field_targets t LEFT JOIN semantic_fields f USING(field_id) "
                        "LEFT JOIN field_localizations l ON l.field_id=t.field_id "
                        "AND l.language=? AND l.sha256=t.target_sha256 "
                        "JOIN artifacts a ON a.sha256=t.target_sha256 "
                        "WHERE t.rule_id=? AND a.language=? "
                        "ORDER BY t.target_sha256, t.target_template_path",
                        (language, rule["rule_id"], language),
                    )]
                    item["static_field_targets"] = [dict(row) for row in db.execute(
                        "SELECT t.field_id, t.relationship, c.identifier_kind, c.printed_identifier, "
                        "c.value_type, c.description FROM rule_static_field_targets t "
                        "JOIN static_field_candidates c ON c.sha256=t.sha256 AND c.field_id=t.field_id "
                        "WHERE t.rule_id=? AND t.sha256=? ORDER BY t.relationship, c.printed_identifier",
                        (rule["rule_id"], digest),
                    )]
                    rules.append(item)
                references = db.execute(
                    "SELECT source_template_path, source_identifier, target_form_id, target_identifier, "
                    "target_identifier_kind, language, relationship, evidence_text "
                    "FROM field_references WHERE sha256=? ORDER BY source_template_path, target_identifier",
                    (digest,),
                ).fetchall()
                normalized_rows = db.execute(
                    "SELECT f.field_id, f.identifier_kind, f.printed_identifier, f.occurrence, "
                        "f.value_type, f.normalization_status, f.method_version, l.description, "
                        "l.filling_instructions, l.localization_status, l.source_template_path, "
                        "COALESCE(l.description_extraction_method, x.accessible_label_method) "
                        "AS description_extraction_method, "
                        "x.format_picture, x.max_length, x.access, "
                    "b.dataset_path_candidate, b.dataset_match_status, b.pdf_field_name_candidate, "
                    "b.pdf_match_status, b.binding_status "
                    "FROM semantic_fields f JOIN field_localizations l ON l.field_id=f.field_id "
                    "JOIN xfa_fields x ON x.sha256=l.sha256 AND x.template_path=l.source_template_path "
                    "LEFT JOIN field_bindings b ON b.field_id=f.field_id AND b.sha256=l.sha256 "
                    "WHERE f.form_id=? AND f.edition_id=? AND l.language=? AND l.sha256=? "
                    "ORDER BY f.identifier_kind, f.printed_identifier, f.occurrence, f.value_type",
                    (form_id, edition["edition_id"], language, digest),
                ).fetchall()
                artifact_semantic_fields = []
                for row in normalized_rows:
                    field = dict(row)
                    override = None
                    if has_mapping_overrides:
                        override = db.execute(
                            "SELECT revision, source_fingerprint, reviewer, rationale, created_at "
                            "FROM mapping_overrides WHERE sha256=? AND template_path=? AND active=1 "
                            "AND revision=(SELECT MAX(latest.revision) FROM mapping_overrides latest "
                            "WHERE latest.sha256=mapping_overrides.sha256 "
                            "AND latest.template_path=mapping_overrides.template_path)",
                            (digest, field["source_template_path"]),
                        ).fetchone()
                    field["mapping_override"] = dict(override) if override else None
                    field["widgets"] = [_widget_coordinate_contract(widget) for widget in db.execute(
                        "SELECT w.widget_index, w.field_name, w.page_index, w.x0, w.y0, w.x1, w.y1, "
                        "w.coordinate_space, w.canonical_x0, w.canonical_y0, w.canonical_x1, w.canonical_y1, "
                        "w.appearance_states_json "
                        "FROM field_binding_widgets bw JOIN widgets w USING(sha256, widget_index) "
                        "WHERE bw.field_id=? AND bw.sha256=? ORDER BY w.widget_index",
                        (row["field_id"], digest),
                    )]
                    field["xfa_geometry"] = [dict(geometry) for geometry in db.execute(
                        "SELECT g.instance_index, g.renderer, g.renderer_version, g.page_index, "
                        "g.x0, g.y0, g.x1, g.y1, g.page_width_points, g.page_height_points, "
                        "g.coordinate_space, g.css_pixels_per_pdf_point, g.pdfjs_field_id, "
                        "g.extraction_method FROM field_bindings b JOIN xfa_rendered_geometry g "
                        "ON g.sha256=b.sha256 AND g.template_path=b.template_path "
                        "WHERE b.field_id=? AND b.sha256=? ORDER BY g.renderer, g.renderer_version",
                        (row["field_id"], digest),
                    )]
                    for widget in field["widgets"]:
                        widget["appearance_states"] = json.loads(widget.pop("appearance_states_json") or "[]")
                    field["options"] = [dict(option) for option in db.execute(
                        "SELECT option_index, option_value, option_label, is_placeholder, "
                        f"is_separator, mapping_status, extraction_method, {option_export_column} "
                        "FROM field_options WHERE field_id=? AND sha256=? ORDER BY option_index",
                        (row["field_id"], digest),
                    )]
                    artifact_semantic_fields.append(field)
                    semantic_fields.append(field)
                capabilities = {
                    row["capability"]: row["status"]
                    for row in db.execute(
                        "SELECT capability, status FROM edition_capabilities "
                        "WHERE edition_id=? AND language=?",
                        (edition["edition_id"], language),
                    ).fetchall()
                }
                artifacts.append({
                    "edition_id": edition["edition_id"],
                    "applicability": edition["applicability"],
                    "published_date": edition["published_date"],
                    "sha256": digest,
                    "source_url": artifact["source_url"],
                    "language": artifact["language"],
                    "byte_size": artifact["byte_size"],
                    "media_type": artifact["media_type"],
                    "resource_kind": artifact["resource_kind"],
                    "text_span_count": artifact["text_span_count"],
                    "vector_item_count": artifact["vector_item_count"],
                    "has_xfa": bool(artifact["has_xfa"]),
                    "signature_status": artifact["signature_status"],
                    "signature_evidence": json.loads(artifact["signature_evidence_json"] or "[]"),
                    "read_status": capabilities.get("read", "not_assessed"),
                    "fill_status": capabilities.get("fill", "not_assessed"),
                    "counts": {
                        "pages": artifact["page_count"],
                        "pdf_fields": artifact["field_count"],
                        "widgets": artifact["widget_count"],
                    "xfa_fields": len(fields),
                    "xfa_field_instances": sum(
                        len(field["instances"]) for field in field_details
                    ),
                    },
                    "pages": [
                        {
                            **dict(row),
                            **({"text_spans": text_spans_by_page.get(row["page_index"], [])}
                               if include_text_spans else {}),
                            **({"vector_items": vector_items_by_page.get(row["page_index"], [])}
                               if include_vector_items else {}),
                        }
                        for row in pages
                    ],
                    "text_span_count": artifact["text_span_count"],
                    "fields": field_details,
                    "semantic_fields": artifact_semantic_fields,
                    "fill_values_schema": _fill_values_schema(
                        artifact_semantic_fields, form_id, edition["edition_id"], language,
                    ),
                    "static_field_candidates": static_field_candidates,
                    "fill_static_values_schema": _fill_static_values_schema(
                        static_field_candidates, form_id, edition["edition_id"], language,
                    ),
                    "static_field_references": static_field_references,
                    "gifi_row_slots": gifi_row_slots,
                    "coverage": _artifact_coverage(db, digest),
                    "raw_pdf_fields": [dict(row) for row in raw_fields],
                    "widgets": [
                        {**_widget_coordinate_contract(row),
                         "appearance_states": json.loads(row["appearance_states_json"] or "[]")}
                        for row in widgets
                    ],
                    "field_references": [dict(row) for row in references],
                })
        return {
            "contract_version": "1",
            "operation": "describe",
            "form": dict(form),
            "localization": dict(localization),
            "localization_sources": localization_sources,
            "edition_localizations": edition_localizations,
            "edition_localization_sources": edition_localization_sources,
            "semantic_fields": semantic_fields,
            "gifi_codes": gifi_codes,
            "dependencies": dependencies,
            "rules": rules,
            "guide_sources": guide_sources,
            "artifacts": artifacts,
        }
