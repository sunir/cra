"""Explicit review and manifest promotion for generic bilingual XFA proposals."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from pathlib import Path
from typing import Any

from pypdf import PdfReader

from .bilingual_xfa_pairs import persist_bilingual_xfa_mapping_draft
from .xfa_mapping_review import merge_reviewed_xfa_fragment


_VALUE_TYPES = {
    "boolean", "date", "decimal", "enum", "identifier", "integer",
    "month_day", "multi_enum", "percentage", "text", "year",
}
_IDENTIFIER_KINDS = {"line", "box", "amount_code", "field_key"}
_COMPATIBLE_TYPES = {
    "text": {"text", "identifier", "date", "year", "month_day"},
    "decimal": {"decimal", "identifier", "integer", "percentage"},
    "boolean": {"boolean"},
    "enum": {"enum", "multi_enum"},
    "percentage": {"percentage", "decimal", "integer"},
    "date": {"date"},
}


def _canonical_pdf_path(value: str) -> str:
    return ".".join(part.split("[")[0] for part in value.split("."))


def _source_checkbox_group_binding(
    database: str | Path, candidate: dict[str, Any],
) -> dict[str, Any]:
    """Revalidate repeated XFA checkbox instances and their native button exports."""
    evidence = candidate["source_evidence"]
    instances = evidence.get("group_instances")
    options = evidence.get("options")
    if (not isinstance(instances, list) or len(instances) < 2
            or not isinstance(options, list) or len(options) != len(instances)):
        raise ValueError("repeated checkbox review requires a complete ordered source group")
    digest = evidence["source_sha256"]
    expected_values = [str(item.get("option_value")) for item in options]
    dataset_paths: set[str] = set()
    dataset_binding_verified = True
    if ([item.get("option_value") for item in instances] != expected_values
            or len(expected_values) != len(set(expected_values))
            or [item.get("option_label") for item in instances]
               != [item.get("option_label") for item in options]):
        raise ValueError("repeated checkbox option values or labels are not in verified order")

    with sqlite3.connect(database) as db:
        document = db.execute(
            "SELECT source_path FROM intake_documents WHERE sha256=?", (digest,),
        ).fetchone()
        validated_instances = []
        for index, instance in enumerate(instances):
            row = db.execute(
                "SELECT c.source_index,c.value_type_candidate,x.template_path,x.accessible_label,"
                "x.input_type,x.control_type,x.printed_identifier,x.dataset_path_candidate,"
                "x.dataset_match_status,x.access,x.control_states_json "
                "FROM intake_field_candidates c JOIN intake_xfa_fields x "
                "ON x.sha256=c.sha256 AND x.field_index=c.source_index "
                "WHERE c.sha256=? AND c.candidate_id=? AND c.source_kind='xfa'",
                (digest, instance.get("candidate_id")),
            ).fetchone()
            widgets = db.execute(
                "SELECT c.control_index,c.field_name,c.field_type,c.page_index,c.x0,c.y0,c.x1,c.y1 "
                "FROM intake_field_widgets w JOIN intake_controls c "
                "ON c.sha256=w.sha256 AND c.control_index=w.control_index "
                "WHERE w.sha256=? AND w.candidate_id=? ORDER BY c.control_index",
                (digest, instance.get("candidate_id")),
            ).fetchall()
            expected_widget = instance.get("widget") or {}
            states = json.loads(row[10] or "[]") if row else []
            on_states = [state.get("value") for state in states if not state.get("is_default")]
            off_states = [state.get("value") for state in states if state.get("is_default")]
            allow_native_off = candidate.get("value_type_candidate") == "enum"
            if (row is None or row[0] != instance.get("field_index")
                    or row[1] != "boolean" or row[2] != instance.get("template_path")
                    or row[3] != instance.get("accessible_label")
                    or row[4:6] != ("boolean", "checkButton")
                    or (instance.get("printed_identifier") is not None
                        and row[6] != instance.get("printed_identifier"))
                    or row[8] not in {"ambiguous_name_candidates", "unique_name_candidate"}
                    or row[9] in {"protected", "readOnly"}
                    or len(widgets) != 1
                    or widgets[0][0] != expected_widget.get("control_index")
                    or widgets[0][1] != expected_widget.get("field_name")
                    or widgets[0][2] != "CheckBox"
                    or instance.get("xfa_on_value") not in on_states
                    or (len(off_states) != 1 and not (allow_native_off and not off_states))
                    or on_states[0] != instance.get("xfa_on_value")
                    or (off_states and off_states[0] != instance.get("xfa_off_value"))
                    or (not off_states and instance.get("xfa_off_value") is not None)):
                raise ValueError("repeated checkbox instance differs from persisted intake evidence")
            if (row[8] == "unique_name_candidate"
                    and row[7] == instance.get("template_path")
                    and row[7] == evidence.get("template_path")):
                dataset_paths.add(row[7])
            else:
                dataset_binding_verified = False
            validated_instances.append({**instance, "widget": {
                "field_name": widgets[0][1], "field_type": widgets[0][2],
                "page_index": widgets[0][3], "bbox": list(widgets[0][4:8]),
            }})

    if document is None or not document[0]:
        raise ValueError("repeated checkbox review requires a retained source PDF")
    pdf_path = Path(document[0])
    if not pdf_path.is_file() or hashlib.sha256(pdf_path.read_bytes()).hexdigest() != digest:
        raise ValueError("source PDF changed or is unavailable for repeated checkbox verification")
    try:
        native_fields = PdfReader(str(pdf_path), strict=True).get_fields() or {}
    except Exception as exc:
        raise ValueError("source PDF native checkbox fields could not be read") from exc
    native_exports = []
    for instance in validated_instances:
        field = native_fields.get(instance["widget"]["field_name"])
        states = [str(item) for item in field.get("/_States_", [])] if isinstance(field, dict) else []
        exports = [state for state in states if state != "/Off"]
        if (not isinstance(field, dict) or str(field.get("/FT")) != "/Btn"
                or len(exports) != 1 or "/Off" not in states
                or exports[0].lstrip("/") != instance["xfa_on_value"]):
            raise ValueError("source PDF checkbox appearance export differs from its XFA on value")
        native_exports.append(exports[0])
    if len(dataset_paths) != 1:
        dataset_binding_verified = False
    return {
        "binding_mode": "xfa_dataset" if dataset_binding_verified else "acroform_only",
        "dataset_path": next(iter(dataset_paths)) if dataset_binding_verified else None,
        "format_picture": None,
        "pdf_template_path": None, "pdf_field_type": "/Btn",
        "widget_count": len(validated_instances), "control_states": [],
        "options": options, "group_instances": validated_instances,
        "native_pdf_exports": native_exports,
    }


def _source_binding(database: str | Path, candidate: dict[str, Any]) -> dict[str, Any]:
    evidence = candidate["source_evidence"]
    if evidence.get("binding_status_candidate") == "repeated_checkbox_group_candidate":
        return _source_checkbox_group_binding(database, candidate)
    with sqlite3.connect(database) as db:
        row = db.execute(
            "SELECT input_type,control_type,format_picture,accessible_label,"
            "dataset_path_candidate,dataset_match_status,pdf_field_candidates_json,"
            "widget_indices_json,access,control_states_json,options_json FROM intake_xfa_fields "
            "WHERE sha256=? AND template_path=? AND field_index=?",
            (evidence["source_sha256"], evidence["template_path"], evidence["field_index"]),
        ).fetchone()
        localization = db.execute(
            "SELECT l.description_candidate,l.description_method "
            "FROM intake_field_localizations l JOIN intake_field_candidates c "
            "USING(sha256,candidate_id) WHERE l.sha256=? AND l.candidate_id=? "
            "AND l.language=? AND c.source_kind='xfa' AND c.source_index=?",
            (evidence["source_sha256"], candidate.get("candidate_id"),
             candidate.get("language"), evidence["field_index"]),
        ).fetchone()
    if row is None:
        raise ValueError("approved proposal is absent from persisted source XFA evidence")
    (input_type, control_type, format_picture, accessible_label, dataset_path,
     dataset_status, pdf_candidates_json, widget_indices_json, access,
     control_states_json, options_json) = row
    widgets = evidence.get("widgets", [])
    pdf_candidates = json.loads(pdf_candidates_json or "[]")
    widget_indices = json.loads(widget_indices_json or "[]")
    control_states = json.loads(control_states_json or "[]")
    options = json.loads(options_json or "[]")
    source_description = localization[0] if localization and localization[0] else accessible_label
    source_description_method = (
        localization[1] if localization and localization[0]
        else evidence.get("description_method")
    )
    if options != evidence.get("options", []):
        raise ValueError("proposal choice options differ from persisted source XFA evidence")
    widget_indices_by_candidate = [widget.get("control_index") for widget in widgets]
    radio_group = (
        input_type == "boolean" and control_type == "exclusiveGroup"
        and len(widgets) == 2 and len(control_states) == 2
        and [state.get("label", "").casefold() for state in control_states]
        in (["yes", "no"], ["oui", "non"])
        and all(state.get("value") for state in control_states)
    )
    if (not (len(widgets) == 1 or radio_group)
            or len(pdf_candidates) != 1 or len(widget_indices) != len(widgets)
            or sorted(widget_indices_by_candidate) != sorted(widget_indices)
            or any(widget.get("field_name") != pdf_candidates[0] for widget in widgets)
            or any(widget.get("field_type") != ("RadioButton" if radio_group else widgets[0].get("field_type"))
                   for widget in widgets)
            or input_type != evidence.get("input_type")
            or control_type != evidence.get("control_type")
            or source_description != candidate.get("description_candidate")
            or source_description_method != evidence.get("description_method")
            or access in {"protected", "readOnly"}):
        raise ValueError("approved proposal must have one verified writable PDF widget")
    if dataset_status == "unique_name_candidate" and dataset_path == evidence["template_path"]:
        binding_mode = "xfa_dataset"
    elif dataset_status in {"explicit_no_bind", "acroform_only_exact_path"}:
        binding_mode = "acroform_only"
    else:
        raise ValueError("approved proposal has no unique executable dataset or AcroForm binding")
    pdf_field_type = {
        "Text": "/Tx", "CheckBox": "/Btn", "RadioButton": "/Btn",
        "ComboBox": "/Ch", "ListBox": "/Ch",
    }.get(widgets[0].get("field_type"))
    if pdf_field_type is None:
        raise ValueError("approved proposal uses an unsupported native PDF widget type")
    return {
        "binding_mode": binding_mode,
        "format_picture": format_picture,
        "pdf_template_path": _canonical_pdf_path(pdf_candidates[0]),
        "pdf_field_name": pdf_candidates[0] if binding_mode == "acroform_only" else None,
        "pdf_field_type": pdf_field_type,
        "widget_count": len(widgets),
        "control_states": control_states,
        "options": options,
    }


def _native_pdf_options(
    database: str | Path, candidate: dict[str, Any], source_binding: dict[str, Any],
) -> list[list[str]]:
    digest = candidate["source_evidence"]["source_sha256"]
    with sqlite3.connect(database) as db:
        row = db.execute(
            "SELECT source_path FROM intake_documents WHERE sha256=?", (digest,),
        ).fetchone()
    if row is None or not row[0]:
        raise ValueError("choice review requires a retained source PDF path")
    pdf_path = Path(row[0])
    if not pdf_path.is_file() or hashlib.sha256(pdf_path.read_bytes()).hexdigest() != digest:
        raise ValueError("source PDF changed or is unavailable for native choice verification")
    field_name = candidate["source_evidence"]["widgets"][0]["field_name"]
    try:
        field = (PdfReader(str(pdf_path), strict=False).get_fields() or {}).get(field_name)
    except Exception as exc:
        raise ValueError("source PDF native choice options could not be read") from exc
    if not isinstance(field, dict) or str(field.get("/FT")) != "/Ch":
        raise ValueError("reviewed dropdown does not resolve to a native PDF choice field")
    raw_options = field.get("/Opt") or []
    options: list[list[str]] = []
    for option in raw_options:
        if isinstance(option, (list, tuple)) and len(option) == 2:
            options.append([str(option[0]), str(option[1])])
        else:
            value = str(option)
            options.append([value, value])
    if not options:
        raise ValueError("native PDF dropdown has no export options")
    return options


def _safe_manifest_fragment(
    candidate: dict[str, Any], decision: dict[str, Any], language: str,
    source_binding: dict[str, Any],
) -> dict[str, Any]:
    evidence = candidate["source_evidence"]
    binding_candidate = evidence.get("binding_status_candidate")
    supported_choice = (
        binding_candidate == "choice_candidate"
        and evidence.get("input_type") == "boolean"
        and evidence.get("control_type") == "exclusiveGroup"
        and source_binding.get("widget_count") == 2
        and len(source_binding.get("control_states", [])) == 2
    )
    supported_dropdown = (
        binding_candidate == "choice_list_candidate"
        and evidence.get("input_type") == "enum"
        and evidence.get("control_type") == "choiceList"
        and source_binding.get("widget_count") == 1
        and bool(source_binding.get("options"))
    )
    if (candidate.get("review_status") != "review_required"
            or evidence.get("candidate_role") != "xfa_ui_control_candidate"
            or not (binding_candidate == "native_candidate" or supported_choice or supported_dropdown)
            or not isinstance(evidence.get("template_path"), str)
            or not evidence["template_path"]
            or evidence.get("input_type") not in _COMPATIBLE_TYPES):
        raise ValueError("approved proposal must have one unique native binding and supported widget")

    value_type = decision.get("value_type")
    if value_type not in _VALUE_TYPES or value_type not in _COMPATIBLE_TYPES[evidence["input_type"]]:
        raise ValueError("reviewed value_type is incompatible with the observed XFA input type")
    identifier_kind = decision.get("identifier_kind")
    if identifier_kind not in _IDENTIFIER_KINDS:
        raise ValueError("approved decision requires a supported identifier_kind")

    mapping: dict[str, Any] = {
        "template_path": evidence["template_path"],
        "value_type": value_type,
        "input_type": evidence["input_type"],
        "control_type": evidence["control_type"],
        "format_picture": source_binding["format_picture"],
        "accessible_label": evidence.get("accessible_label") or candidate["description_candidate"],
        "pdf_template_path": source_binding["pdf_template_path"],
        "pdf_field_type": source_binding["pdf_field_type"],
        "binding_mode": source_binding["binding_mode"],
        "identifier_kind": identifier_kind,
    }
    if source_binding.get("pdf_field_name") is not None:
        mapping["pdf_field_name"] = source_binding["pdf_field_name"]
    descriptions = decision.get("descriptions")
    if descriptions is not None:
        description = descriptions.get(language) if isinstance(descriptions, dict) else None
        if not isinstance(description, str) or not description.strip():
            raise ValueError("localized reviewer descriptions must provide non-empty English and French text")
        mapping["description"] = description.strip()
    if identifier_kind == "field_key":
        semantic_key = decision.get("semantic_key")
        if not isinstance(semantic_key, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", semantic_key):
            raise ValueError("field_key decisions require a lowercase snake_case semantic_key")
        if candidate.get("printed_identifier") is not None:
            raise ValueError("field_key decisions cannot replace a sourced printed identifier")
        mapping["semantic_key"] = semantic_key
    else:
        printed_identifier = candidate.get("printed_identifier")
        if not isinstance(printed_identifier, str) or not printed_identifier.strip():
            raise ValueError("line/box decisions require a sourced printed identifier")
        if decision.get("printed_identifier", printed_identifier) != printed_identifier:
            raise ValueError("reviewed printed identifier differs from sourced proposal evidence")
        mapping["printed_identifier"] = printed_identifier
        mapping["occurrence"] = candidate["occurrence_candidate"]
    return mapping


def _reviewed_repeated_checkbox_mapping(
    candidate: dict[str, Any], decision: dict[str, Any], language: str,
    source_binding: dict[str, Any],
) -> dict[str, Any]:
    """Create a reviewed manifest mapping for one source-verified checkbox choice group."""
    evidence = candidate["source_evidence"]
    value_type = candidate.get("value_type_candidate")
    if (candidate.get("review_status") != "review_required"
            or evidence.get("binding_status_candidate") != "repeated_checkbox_group_candidate"
            or value_type not in {"enum", "multi_enum"}
            or decision.get("value_type") != value_type
            or source_binding.get("widget_count", 0) < 2):
        raise ValueError("repeated checkbox group is not a supported multi-select proposal")
    identifier_kind = decision.get("identifier_kind")
    if identifier_kind not in _IDENTIFIER_KINDS or identifier_kind == "field_key":
        raise ValueError("repeated checkbox groups require a printed line or box identifier")
    printed_identifier = candidate.get("printed_identifier")
    if (not isinstance(printed_identifier, str) or not printed_identifier
            or decision.get("printed_identifier", printed_identifier) != printed_identifier):
        raise ValueError("reviewed checkbox group identifier differs from sourced evidence")

    localized = (decision.get("option_mappings") or {}).get(language)
    if not isinstance(localized, dict):
        raise ValueError("checkbox group approvals require explicit bilingual option labels and exports")
    options = source_binding["options"]
    instances = source_binding["group_instances"]
    labels = localized.get("option_labels")
    exports = localized.get("pdf_export_values")
    if (not isinstance(labels, list) or len(labels) != len(options)
            or not isinstance(exports, list) or len(exports) != len(options)
            or any(not isinstance(value, str) or not value for value in [*labels, *exports])):
        raise ValueError("reviewed checkbox labels and exports must cover every option")
    for option, label, export in zip(options, labels, exports, strict=True):
        if label.strip().casefold() != option["option_label"].strip().casefold():
            raise ValueError("reviewed checkbox label differs from localized XFA option evidence")
        index = option["option_index"]
        if export != source_binding["native_pdf_exports"][index].lstrip("/"):
            raise ValueError("reviewed checkbox export differs from its exact native widget state")

    descriptions = decision.get("descriptions")
    description = descriptions.get(language) if isinstance(descriptions, dict) else None
    if description is None:
        description = candidate.get("description_candidate")
    if not isinstance(description, str) or not description.strip():
        raise ValueError("reviewed checkbox group requires a localized description")
    group_options = []
    for index, (option, instance, label, export) in enumerate(
        zip(options, instances, labels, exports, strict=True)
    ):
        group_options.append({
            "option_index": index,
            "option_value": option["option_value"],
            "option_label": label.strip(),
            "xfa_on_value": instance["xfa_on_value"],
            "xfa_off_value": instance["xfa_off_value"],
            "xfa_accessible_label": instance["accessible_label"],
            "xfa_template_path": instance["template_path"],
            "pdf_field_path": instance["widget"]["field_name"],
            "pdf_export_value": export,
        })
    return {
        "template_path": evidence["template_path"],
        "value_type": value_type,
        "binding_mode": source_binding["binding_mode"],
        "identifier_kind": identifier_kind,
        "printed_identifier": printed_identifier,
        "occurrence": candidate["occurrence_candidate"],
        "accessible_label": candidate["description_candidate"],
        "description": description.strip(),
        "options": group_options,
    }


def _reviewed_option_mapping(
    candidate: dict[str, Any], decision: dict[str, Any], language: str,
    database: str | Path, source_binding: dict[str, Any],
) -> dict[str, Any]:
    reviewed = decision.get("option_mappings")
    localized = reviewed.get(language) if isinstance(reviewed, dict) else None
    if not isinstance(localized, dict):
        raise ValueError("dropdown approvals require reviewed option labels and exports in both languages")
    xfa_options = source_binding["options"]
    option_values = [item.get("option_value") for item in xfa_options]
    option_labels = localized.get("option_labels")
    export_values = localized.get("pdf_export_values")
    if (not option_values or any(not isinstance(value, str) for value in option_values)
            or not isinstance(option_labels, list) or len(option_labels) != len(option_values)
            or any(not isinstance(label, str) for label in option_labels)
            or not isinstance(export_values, list) or len(export_values) != len(option_values)
            or any(not isinstance(value, str) for value in export_values)):
        raise ValueError("reviewed dropdown option labels and exports must cover every source option")
    for observed, reviewed_label in zip(xfa_options, option_labels, strict=True):
        source_label = observed.get("option_label", "")
        if source_label and source_label.strip().casefold() != reviewed_label.strip().casefold():
            raise ValueError("reviewed choice label differs from the localized XFA option evidence")
    native_options = _native_pdf_options(database, candidate, source_binding)
    native_exports = [pair[0] for pair in native_options]
    if (len(set(export_values)) != len(export_values)
            or any(value not in native_exports for value in export_values)):
        raise ValueError("reviewed dropdown exports do not uniquely match native PDF choices")
    return {
        "template_path": candidate["source_evidence"]["template_path"],
        "accessible_label": candidate["description_candidate"],
        "pdf_template_path": source_binding["pdf_template_path"],
        "option_values": option_values,
        "option_labels": option_labels,
        "pdf_export_values": export_values,
        "native_pdf_options": native_options,
    }


def review_bilingual_xfa_mapping_draft(
    draft: dict[str, Any], reviewer: str, decisions: list[dict[str, Any]],
    database: str | Path, manifests: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Apply explicit per-field review decisions and return two pinned manifest drafts.

    Unmentioned proposals remain unreviewed. This function only emits reviewed
    manifest content; it does not ingest a catalog or promote artifact capability.
    """
    if (draft.get("operation") != "draft_bilingual_xfa_mappings"
            or draft.get("contract_version") != "1"
            or draft.get("review_required") is not True
            or draft.get("semantic_mapping_created") is not False
            or draft.get("applicable_to_ingest") is not False):
        raise ValueError("input must be a review-required, non-applicable bilingual XFA draft")
    if not isinstance(reviewer, str) or not reviewer.strip():
        raise ValueError("reviewer must be non-empty text")
    if not isinstance(decisions, list):
        raise ValueError("decisions must be a list")
    if set(manifests) != {"en", "fr"}:
        raise ValueError("English and French source manifests are required")

    persist_bilingual_xfa_mapping_draft(database, draft)
    source_hashes = draft.get("source_hashes", {})
    for language in ("en", "fr"):
        manifest = manifests[language]
        if (manifest.get("language") != language
                or manifest.get("form_id") != draft.get("form_id")
                or manifest.get("edition") != draft.get("edition_id")
                or manifest.get("sha256") != source_hashes.get(language)):
            raise ValueError(f"{language} source manifest identity does not match the bilingual draft")

    by_field: dict[str, dict[str, dict[str, Any]]] = {}
    for candidate in draft.get("mapping_candidates", []):
        field_id = candidate.get("field_id_candidate")
        language = candidate.get("language")
        if not isinstance(field_id, str) or language not in {"en", "fr"}:
            raise ValueError("draft contains a candidate without a bilingual field identity")
        localized = by_field.setdefault(field_id, {})
        if language in localized:
            raise ValueError("draft contains duplicate localized candidates for a field")
        localized[language] = candidate
    if any(set(localized) != {"en", "fr"} for localized in by_field.values()):
        raise ValueError("reviewable proposal must have both English and French candidates")

    decisions_by_id: dict[str, dict[str, Any]] = {}
    for decision in decisions:
        if not isinstance(decision, dict):
            raise ValueError("each review decision must be an object")
        field_id = decision.get("field_id_candidate")
        if field_id not in by_field:
            raise ValueError("review decision refers to a field outside this draft")
        if field_id in decisions_by_id:
            raise ValueError("review decisions must contain each field ID once")
        if decision.get("decision") not in {"approve", "exclude"}:
            raise ValueError("decision must be approve or exclude")
        if decision["decision"] == "exclude" and not str(decision.get("rationale", "")).strip():
            raise ValueError("excluded proposals require a review rationale")
        decisions_by_id[field_id] = decision

    reviewed_manifests: dict[str, dict[str, Any]] = {}
    approved_count = 0
    approved_option_count = 0
    approved_checkbox_group_count = 0
    excluded_count = 0
    for language in ("en", "fr"):
        fragment_mappings: list[dict[str, Any]] = []
        fragment_option_mappings: list[dict[str, Any]] = []
        fragment_checkbox_group_mappings: list[dict[str, Any]] = []
        excluded_candidates: list[dict[str, str]] = []
        for field_id, localized in by_field.items():
            decision = decisions_by_id.get(field_id)
            if decision is None:
                continue
            candidate = localized[language]
            if decision["decision"] == "exclude":
                excluded_candidates.append({
                    "template_path": candidate["source_evidence"]["template_path"],
                    "rationale": decision["rationale"].strip(),
                })
                continue
            counterpart = localized["fr" if language == "en" else "en"]
            for item in (candidate, counterpart):
                evidence = item["source_evidence"]
                if evidence.get("source_sha256") != source_hashes[item["language"]]:
                    raise ValueError("proposal source provenance or reviewed type evidence is inconsistent")
                if (evidence.get("value_type_method") == "bilingual_localized_identifier_label_cues_v1"
                        and item.get("value_type_candidate") != "identifier"):
                    raise ValueError("proposal source provenance or reviewed type evidence is inconsistent")
            if (candidate.get("value_type_candidate") != counterpart.get("value_type_candidate")
                    or candidate.get("printed_identifier") != counterpart.get("printed_identifier")
                    or candidate.get("field_key_candidate") != counterpart.get("field_key_candidate")
                    or candidate.get("occurrence_candidate") != counterpart.get("occurrence_candidate")):
                raise ValueError("bilingual proposal identity differs between localized candidates")
            source_binding = _source_binding(database, candidate)
            counterpart_binding = _source_binding(database, counterpart)
            is_checkbox_group = (
                candidate.get("source_evidence", {}).get("binding_status_candidate")
                == "repeated_checkbox_group_candidate"
            )
            if is_checkbox_group:
                if (counterpart.get("value_type_candidate") != candidate.get("value_type_candidate")
                        or source_binding.get("widget_count") != counterpart_binding.get("widget_count")
                        or source_binding.get("pdf_field_type") != counterpart_binding.get("pdf_field_type")):
                    raise ValueError("English and French checkbox groups have incompatible bindings")
                mapping = _reviewed_repeated_checkbox_mapping(
                    candidate, decision, language, source_binding,
                )
                counterpart_mapping = _reviewed_repeated_checkbox_mapping(
                    counterpart, decision, "fr" if language == "en" else "en", counterpart_binding,
                )
                if ((mapping["identifier_kind"], mapping["printed_identifier"],
                     mapping["occurrence"], mapping["value_type"])
                        != (counterpart_mapping["identifier_kind"],
                            counterpart_mapping["printed_identifier"],
                            counterpart_mapping["occurrence"], counterpart_mapping["value_type"])):
                    raise ValueError("review decisions produce different English and French group identities")
                for existing in manifests[language].get("xfa_repeated_checkbox_group_mappings", []):
                    if (existing.get("template_path") == mapping["template_path"]
                            and existing != mapping):
                        raise ValueError("reviewed checkbox group conflicts with an existing manifest mapping")
                fragment_checkbox_group_mappings.append(mapping)
                continue
            if source_binding != counterpart_binding:
                # Paths differ by language, but the binding mode and widget type
                # must agree; the exact paths are artifact-specific evidence.
                if (source_binding["binding_mode"] != counterpart_binding["binding_mode"]
                        or source_binding["pdf_field_type"] != counterpart_binding["pdf_field_type"]):
                    raise ValueError("English and French proposals use incompatible runtime bindings")
            mapping = _safe_manifest_fragment(candidate, decision, language, source_binding)
            counterpart_mapping = _safe_manifest_fragment(
                counterpart, decision, "fr" if language == "en" else "en", counterpart_binding,
            )
            identity = (
                mapping["identifier_kind"], mapping.get("printed_identifier"),
                mapping.get("semantic_key"), mapping.get("occurrence", 0), mapping["value_type"],
            )
            counterpart_identity = (
                counterpart_mapping["identifier_kind"], counterpart_mapping.get("printed_identifier"),
                counterpart_mapping.get("semantic_key"),
                counterpart_mapping.get("occurrence", 0), counterpart_mapping["value_type"],
            )
            if identity != counterpart_identity:
                raise ValueError("review decisions produce different English and French identities")
            for existing in manifests[language].get("xfa_field_mappings", []):
                if existing.get("template_path") == mapping["template_path"] and existing != mapping:
                    raise ValueError("reviewed mapping conflicts with an existing manifest mapping")
            if candidate.get("source_evidence", {}).get("control_type") == "choiceList":
                option_mapping = _reviewed_option_mapping(
                    candidate, decision, language, database, source_binding,
                )
                for existing in manifests[language].get("xfa_option_mappings", []):
                    if (existing.get("template_path") == option_mapping["template_path"]
                            and existing != option_mapping):
                        raise ValueError("reviewed options conflict with existing manifest option mappings")
                fragment_option_mappings.append(option_mapping)
            fragment_mappings.append(mapping)

        fragment = {
            "contract_version": "1",
            "operation": "review_xfa_mapping_proposal",
            "status": "reviewed_manifest_fragment",
            "reviewer": reviewer.strip(),
            "source_sha256": source_hashes[language],
            "form_id": draft["form_id"],
            "edition": draft["edition_id"],
            "language": language,
            "approved_mapping_count": len(fragment_mappings),
            "approved_option_mapping_count": len(fragment_option_mappings),
            "approved_repeated_checkbox_group_count": len(fragment_checkbox_group_mappings),
            "excluded_candidate_count": len(excluded_candidates),
            "xfa_field_mappings": fragment_mappings,
            "xfa_option_mappings": fragment_option_mappings,
            "xfa_repeated_checkbox_group_mappings": fragment_checkbox_group_mappings,
            "excluded_candidates": excluded_candidates,
            "applied_to_catalog": False,
            "capability_promoted": False,
        }
        reviewed_manifests[language] = merge_reviewed_xfa_fragment(manifests[language], fragment)
        if language == "en":
            approved_count = len(fragment_mappings)
            approved_option_count = len(fragment_option_mappings)
            approved_checkbox_group_count = len(fragment_checkbox_group_mappings)
            excluded_count = len(excluded_candidates)
        elif (approved_count != len(fragment_mappings)
              or approved_option_count != len(fragment_option_mappings)
              or approved_checkbox_group_count != len(fragment_checkbox_group_mappings)
              or excluded_count != len(excluded_candidates)):
            raise ValueError("English and French review decision counts differ")

    return {
        "contract_version": "1",
        "operation": "review_bilingual_xfa_mapping_draft",
        "status": "reviewed_manifest_pair",
        "reviewer": reviewer.strip(),
        "form_id": draft["form_id"],
        "edition": draft["edition_id"],
        "approved_field_count": approved_count + approved_checkbox_group_count,
        "approved_option_mapping_count": approved_option_count,
        "approved_repeated_checkbox_group_count": approved_checkbox_group_count,
        "excluded_field_count": excluded_count,
        "unreviewed_field_count": len(by_field) - len(decisions_by_id),
        "applied_to_catalog": False,
        "capability_promoted": False,
        "reviewed_manifests": reviewed_manifests,
    }
