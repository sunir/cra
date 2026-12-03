"""Review-only bilingual pairing and draft generation for XFA intake."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from .generic_intake import _candidate_role, _ensure_schema
from .generic_runtime import _source_xfa_candidates

BILINGUAL_XFA_PAIRING_METHOD = "localized_xfa_component_alias_with_reviewed_checkbox_groups-v7"


def _normalized_label(value: str | None) -> str:
    return "".join(
        char for char in unicodedata.normalize("NFKD", (value or "").casefold())
        if not unicodedata.combining(char)
    )


def _localized_identifier_label_cue(language: str, label: str | None) -> bool:
    normalized = _normalized_label(label)
    if language == "en":
        return bool(re.search(
            r"\b(registration|account|business|policy|reference|identification|id|social insurance)\s+number\b|\bidentifier\b",
            normalized,
        ))
    if language == "fr":
        return bool(re.search(
            r"\bnumero\s+(?:d['’]?agrement|d['’]?enregistrement|d['’]?inscription|"
            r"d['’]?entreprise|de compte|de reference|d['’]?identification|d['’]?assurance sociale)\b|\bidentifiant\b",
            normalized,
        ))
    return False


def _bilingual_identifier_label_cue(english: str | None, french: str | None) -> bool:
    """Require independent identifier wording in both localized labels."""
    return (_localized_identifier_label_cue("en", english)
            and _localized_identifier_label_cue("fr", french))


def _bilingual_xfa_path_key(path: str) -> str:
    """Normalize known localized cell and redundant subform components."""
    components = [
        re.sub(r"^cellule(?=\d|$)", "cell", component)
        for component in path.casefold().split(".")
    ]
    normalized = []
    index = 0
    while index < len(components):
        component = components[index]
        # Some CRA editions include both `Table_sf.Table` in the English
        # template and only `Table` in French. Collapse only an adjacent exact
        # `_sf`/base-name duplicate; retain all other structural components.
        if (component.endswith("_sf") and index + 1 < len(components)
                and components[index + 1] == component[:-3]):
            index += 1
            continue
        normalized.append(component)
        index += 1
    return ".".join(normalized)


def _bilingual_xfa_table_row_suffix(path: str) -> str | None:
    """Identify a hash-pinned, uniquely checkable table-row/cell suffix."""
    components = [
        re.sub(r"^cellule(?=\d|$)", "cell", component)
        for component in path.casefold().split(".")
    ]
    normalized = ".".join(components)
    match = re.search(
        r"(?:^|\.)(p\d+_table_\d+\.p\d+_table_row\d+\.cell\d+)$",
        normalized,
    )
    return match.group(1) if match else None


def _repeated_checkbox_groups(document: dict[str, Any], language: str) -> list[dict[str, Any]]:
    """Build review-only groups from distinctly bound, ordered checkbox options."""
    fields_by_path: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for field in document["fields"]:
        if field.get("control_type") == "checkButton" and field.get("input_type") == "boolean":
            fields_by_path[str(field.get("template_path"))].append(field)

    result = []
    for path, fields in fields_by_path.items():
        fields.sort(key=lambda item: item["field_index"])
        if len(fields) < 2:
            continue
        line_ids = set()
        option_rows = []
        for expected, field in enumerate(fields, start=1):
            label = str(field.get("accessible_label") or "")
            option_match = re.search(r"\bOption\s+(\d+)\.", label, re.IGNORECASE)
            if (option_match is None or int(option_match.group(1)) != expected
                    or str(field.get("printed_identifier")) != str(expected)
                    or field.get("candidate_role") != "xfa_ui_control_candidate"
                    or len(field.get("widgets", [])) != 1):
                option_rows = []
                break
            line_match = re.search(r"\b(?:line|ligne)\s+(\d{5})\b", label, re.IGNORECASE)
            if line_match:
                line_ids.add(line_match.group(1))
            widget = field["widgets"][0]
            widget_suffix = re.search(r"\[(\d+)\]$", str(widget.get("field_name", "")))
            if widget_suffix is None or int(widget_suffix.group(1)) != expected - 1:
                option_rows = []
                break
            states = field.get("control_states", [])
            on_states = [state for state in states if not state.get("is_default")]
            off_states = [state for state in states if state.get("is_default")]
            if (not on_states or len(off_states) != 1
                    or not isinstance(on_states[0].get("value"), str)
                    or not isinstance(off_states[0].get("value"), str)):
                option_rows = []
                break
            option_label = re.sub(
                r"^.*?\b(?:line|ligne)\s+\d{5}\.\s*Option\s+1\.\s*"
                if expected == 1 else rf"^\s*Option\s+{expected}\.\s*",
                "", label, count=1, flags=re.IGNORECASE,
            ).strip()
            if not option_label:
                option_rows = []
                break
            option_rows.append({
                "option_index": expected - 1,
                "option_value": str(expected),
                "option_label": option_label,
                "printed_identifier": field.get("printed_identifier"),
                "candidate_id": field["candidate_id"],
                "field_index": field["field_index"],
                "template_path": path,
                "accessible_label": label,
                "xfa_on_value": on_states[0]["value"],
                "xfa_off_value": off_states[0]["value"],
                "widget": widget,
            })
        if not option_rows or len(line_ids) != 1:
            continue
        prompt = re.split(r"\bOption\s+1\.", fields[0]["accessible_label"], maxsplit=1,
                          flags=re.IGNORECASE)[0].strip()
        if not prompt:
            continue
        multi_select_cue = (
            re.search(r"\b(?:tick|check|select) the boxes that apply\b|\ball that apply\b",
                      prompt, re.IGNORECASE)
            if language == "en" else
            re.search(r"\bcochez les cases qui s'appliquent\b|\bcochez toutes les cases\b",
                      prompt, re.IGNORECASE)
        )
        if multi_select_cue is None:
            continue
        result.append({
            "language": language,
            "printed_identifier": next(iter(line_ids)),
            "template_path": path,
            "candidate_id": fields[0]["candidate_id"],
            "field_index": fields[0]["field_index"],
            "description_candidate": prompt,
            "options": option_rows,
        })
    return result


def _exclusive_checkbox_groups(
    database: str | Path, document: dict[str, Any], language: str,
) -> list[dict[str, Any]]:
    """Find line-level checkbox choices only when page text says exactly one applies."""
    digest = document["identity"].get("sha256")
    if not digest:
        return []
    with sqlite3.connect(database) as db:
        page_texts = [row[0] or "" for row in db.execute(
            "SELECT text_content FROM intake_pages WHERE sha256=? ORDER BY page_index", (digest,),
        )]
    cue = (r"\btick\s+only\s+one\s+of\s+the\s+following\b" if language == "en"
           else r"\bcochez\s+une\s+seule\s+des\s+cases\s+suivantes\b")
    prompt_text = next((text for text in page_texts if re.search(cue, _normalized_label(text))), None)
    if prompt_text is None:
        return []
    line_prompt = re.search(
        rf"\b300\s+(.{{0,240}}?{cue}.{{0,200}})", _normalized_label(prompt_text), re.IGNORECASE,
    )
    if line_prompt is None:
        return []
    by_line: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for field in document["fields"]:
        label = str(field.get("accessible_label") or "")
        identifier = re.search(r"\b(?:line|ligne)\s+(\d{3,5})\b", label, re.IGNORECASE)
        option = re.search(r"\b(?:box|case)\s+(\d{1,2})\.", label, re.IGNORECASE)
        if (identifier and option and field.get("input_type") == "boolean"
                and field.get("control_type") == "checkButton"):
            by_line[identifier.group(1)].append({"field": field, "number": int(option.group(1))})

    groups = []
    for line, items in by_line.items():
        if line not in line_prompt.group(0) or len(items) < 2:
            continue
        items.sort(key=lambda item: item["number"])
        numbers = [item["number"] for item in items]
        if len(numbers) != len(set(numbers)):
            continue
        options = []
        valid = True
        for index, item in enumerate(items):
            field = item["field"]
            widgets = field.get("widgets", [])
            states = field.get("control_states", [])
            on_states = [state for state in states if not state.get("is_default")]
            off_states = [state for state in states if state.get("is_default")]
            if (field.get("candidate_role") != "xfa_ui_control_candidate" or len(widgets) != 1
                    or len(on_states) != 1 or len(off_states) > 1
                    or not on_states[0].get("value")):
                valid = False
                break
            label = field["accessible_label"]
            match = re.search(r"\b(?:box|case)\s+(\d{1,2})\.\s*(.*)$", label, re.IGNORECASE | re.DOTALL)
            if match is None:
                valid = False
                break
            options.append({
                "option_index": index, "option_value": f"{item['number']:02d}",
                "option_label": match.group(2).strip(),
                "candidate_id": field["candidate_id"], "field_index": field["field_index"],
                "template_path": field["template_path"], "printed_identifier": field["printed_identifier"],
                "accessible_label": label, "xfa_on_value": on_states[0]["value"],
                "xfa_off_value": off_states[0]["value"] if off_states else None,
                "widget": widgets[0],
            })
        if not valid or len(options) != len(items):
            continue
        first = items[0]["field"]
        groups.append({
            "language": language, "printed_identifier": line,
            "template_path": first["template_path"], "candidate_id": first["candidate_id"],
            "template_paths": sorted({item["field"]["template_path"] for item in items}),
            "field_index": first["field_index"], "description_candidate": line_prompt.group(1).strip(),
            "selection_mode": "single", "value_type": "enum", "options": options,
            "group_instances": options, "widgets": [item["widget"] for item in options],
        })
    return groups


def _load_xfa_document(db: sqlite3.Connection, digest: str, language: str) -> dict[str, Any]:
    db.row_factory = sqlite3.Row
    document = db.execute(
        "SELECT source_form_id,source_language,detected_form_id FROM intake_documents WHERE sha256=?",
        (digest,),
    ).fetchone()
    if document is None:
        raise ValueError(f"{language} PDF hash is not present in generic intake")
    if document["source_language"] != language:
        raise ValueError(f"selected {language} PDF is not source-labeled {language}")
    try:
        db.execute("SELECT 1 FROM intake_xfa_fields LIMIT 1")
    except sqlite3.OperationalError as exc:
        raise ValueError("database does not contain generic XFA intake") from exc
    rows = db.execute(
        "SELECT x.field_index,x.template_path,x.field_name,x.input_type,x.control_type,"
        "x.format_picture,x.accessible_label,x.label_method,x.printed_identifier,"
        "x.identifier_kind,x.fill_instruction_candidate,x.instruction_method,"
        "x.options_json,x.control_states_json,x.bind_match,x.bind_ref,"
        "x.dataset_path_candidate,x.dataset_match_status,x.widget_indices_json,"
        "c.candidate_id,c.value_type_candidate,c.value_type_method,c.printed_option_identifier,"
        "c.review_status,l.description_candidate AS localized_description_candidate,"
        "l.description_method AS localized_description_method "
        "FROM intake_xfa_fields x LEFT JOIN intake_field_candidates c "
        "ON c.sha256=x.sha256 AND c.source_kind='xfa' AND c.source_index=x.field_index "
        "LEFT JOIN intake_field_localizations l "
        "ON l.sha256=c.sha256 AND l.candidate_id=c.candidate_id AND l.language=? "
        "WHERE x.sha256=? ORDER BY x.field_index", (language, digest),
    ).fetchall()
    if not rows:
        raise ValueError(f"{language} PDF has no extracted XFA fields")
    control_indices = sorted({
        index for row in rows for index in json.loads(row["widget_indices_json"] or "[]")
    })
    controls = {}
    if control_indices:
        marks = ",".join("?" for _ in control_indices)
        controls = {
            row["control_index"]: dict(row) for row in db.execute(
                f"SELECT control_index,field_name,field_type,page_index,x0,y0,x1,y1,tooltip "
                f"FROM intake_controls WHERE sha256=? AND control_index IN ({marks})",
                [digest, *control_indices],
            )
        }
    fields = []
    for row in rows:
        field = dict(row)
        field["candidate_id"] = field["candidate_id"] or f"xfa:{field['field_index']:05d}"
        field["description_candidate"] = (
            field.pop("localized_description_candidate") or field.get("accessible_label")
        )
        field["description_method"] = (
            field.pop("localized_description_method") or field.get("label_method")
        )
        field["candidate_role"], field["candidate_role_method"] = _candidate_role(
            "xfa", field.get("control_type")
        )
        field["options"] = json.loads(field.pop("options_json") or "[]")
        field["control_states"] = json.loads(field.pop("control_states_json") or "[]")
        field["widgets"] = [
            {**controls[index], "bbox_coordinate_space": "pymupdf_page_top_left_points"}
            for index in json.loads(field.pop("widget_indices_json") or "[]") if index in controls
        ]
        field["review_status"] = field["review_status"] or "review_required"
        fields.append(field)
    return {"identity": {**dict(document), "sha256": digest}, "fields": fields}


def suggest_bilingual_xfa_pairs(
    database: str | Path, english_sha256: str, french_sha256: str,
) -> dict[str, Any]:
    """Align XFA fields using exact case-folded paths and retain conflicts."""
    with sqlite3.connect(database) as db:
        en_doc = _load_xfa_document(db, english_sha256, "en")
        fr_doc = _load_xfa_document(db, french_sha256, "fr")
    runtime_fields = {}
    for digest in (english_sha256, french_sha256):
        _, candidates = _source_xfa_candidates(database, digest)
        runtime_fields[digest] = {
            candidate["candidate_id"]: candidate for candidate in candidates
        }
    for digest, document in ((english_sha256, en_doc), (french_sha256, fr_doc)):
        for field in document["fields"]:
            runtime = runtime_fields[digest].get(field["candidate_id"], {})
            field["binding_status_candidate"] = runtime.get("path_status", "unsupported")
            field["binding_status_method"] = "generic_xfa_runtime_path_analysis_v1"
    en_form = en_doc["identity"]["source_form_id"] or en_doc["identity"]["detected_form_id"]
    fr_form = fr_doc["identity"]["source_form_id"] or fr_doc["identity"]["detected_form_id"]
    if not en_form or en_form != fr_form:
        raise ValueError("selected PDFs must have the same sourced or detected CRA form ID")

    def group(fields: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for field in fields:
            path = field.get("template_path")
            if isinstance(path, str) and path:
                grouped[_bilingual_xfa_path_key(path)].append(field)
        return grouped

    en_by_path, fr_by_path = group(en_doc["fields"]), group(fr_doc["fields"])
    pairs = []
    for path in sorted(set(en_by_path) | set(fr_by_path)):
        en_matches, fr_matches = en_by_path.get(path, []), fr_by_path.get(path, [])
        en = en_matches[0] if len(en_matches) == 1 else None
        fr = fr_matches[0] if len(fr_matches) == 1 else None
        if not en_matches or not fr_matches:
            status = "missing_path_counterpart"
        elif len(en_matches) != 1 or len(fr_matches) != 1:
            status = "ambiguous_normalized_path"
        elif (en["candidate_role"] != "xfa_ui_control_candidate"
              or fr["candidate_role"] != "xfa_ui_control_candidate"):
            status = "no_recognized_ui_control"
        elif (en["printed_identifier"] or None) != (fr["printed_identifier"] or None):
            status = "path_printed_identifier_conflict"
        elif en["value_type_candidate"] != fr["value_type_candidate"]:
            status = "path_value_type_conflict"
        elif any(field["binding_status_candidate"] not in {
                "candidate", "native_candidate", "shared_candidate", "choice_candidate",
                "choice_list_candidate",
            } for field in (en, fr)):
            status = "runtime_binding_unavailable"
        else:
            status = "unique_xfa_path_match_requires_review"
        pairing_basis = (
            "localized_xfa_component_alias"
            if en and fr and en["template_path"].casefold() != fr["template_path"].casefold()
            else "casefolded_exact_xfa_path"
        )
        if (status == "unique_xfa_path_match_requires_review"
                and pairing_basis == "localized_xfa_component_alias"):
            status = "unique_xfa_component_alias_match_requires_review"
        pairs.append({
            "path_match_key": path, "pairing_status": status,
            "pairing_basis": pairing_basis,
            "english_candidate": _public_xfa_candidate(en) if en else None,
            "french_candidate": _public_xfa_candidate(fr) if fr else None,
            "review_status": "review_required", "semantic_equivalence_asserted": False,
        })

    option_pairs = []

    # Some localized PDFs rename the repeated parent component itself. Pair
    # complete check-button groups only when the final component, option-ID
    # set, uniqueness, and per-option value types all agree.
    def localized_option_groups(
        document: dict[str, Any],
    ) -> dict[tuple[str, str], tuple[str, dict[str, dict[str, Any]]]]:
        grouped: dict[tuple[str, str], dict[str, dict[str, Any]]] = defaultdict(dict)
        raw_parents: dict[tuple[str, str], str] = {}
        duplicates = set()
        for field in document["fields"]:
            option_id = field.get("printed_option_identifier")
            if (field.get("control_type") != "checkButton"
                    or field.get("candidate_role") != "xfa_ui_control_candidate"
                    or field.get("binding_status_candidate") != "duplicate_candidate"
                    or not option_id):
                continue
            components = str(field.get("template_path", "")).split(".")
            if len(components) < 2:
                continue
            component = components[-1].casefold()
            parent = ".".join(components[:-1])
            normalized_parent = re.sub(r"[^a-z0-9]", "", parent.casefold())
            # CRA localized editions sometimes use a singular English
            # component and its French plural (SpecialtyList /
            # Specialties_List). Restrict this alias to the list morphology.
            normalized_parent = normalized_parent.replace("ieslist", "ylist")
            group_key = (normalized_parent, component)
            option_id = str(option_id)
            if option_id in grouped[group_key]:
                duplicates.add(group_key)
            grouped[group_key][option_id] = field
            raw_parents[group_key] = parent
        return {key: (raw_parents[key], options) for key, options in grouped.items()
                if key not in duplicates}

    en_option_groups = localized_option_groups(en_doc)
    fr_option_groups = localized_option_groups(fr_doc)
    removed_option_paths = set()
    for group_key in sorted(set(en_option_groups) & set(fr_option_groups)):
        en_parent, en_options = en_option_groups[group_key]
        fr_parent, fr_options = fr_option_groups[group_key]
        if en_parent.casefold() == fr_parent.casefold():
            continue
        if set(en_options) != set(fr_options):
            continue
        if any(en_options[key].get("value_type_candidate") != fr_options[key].get("value_type_candidate")
               for key in en_options):
            continue
        removed_option_paths.update(
            _bilingual_xfa_path_key(field["template_path"])
            for field in [*en_options.values(), *fr_options.values()]
        )
        for option_id in sorted(en_options, key=lambda value: (not value.isdigit(), int(value) if value.isdigit() else value)):
            option_pairs.append({
                "path_match_key": f"component:{group_key[0]}.{group_key[1]}#option:{option_id}",
                "pairing_status": "unique_printed_option_identifier_match_requires_review",
                "pairing_basis": "unique_printed_option_identifier_and_type",
                "english_candidate": _public_xfa_candidate(en_options[option_id]),
                "french_candidate": _public_xfa_candidate(fr_options[option_id]),
                "review_status": "review_required", "semantic_equivalence_asserted": False,
            })
    if removed_option_paths:
        pairs = [pair for pair in pairs if pair["path_match_key"] not in removed_option_paths]
    if option_pairs:
        pairs.extend(option_pairs)

    en_checkbox_groups = (
        _repeated_checkbox_groups(en_doc, "en")
        + _exclusive_checkbox_groups(database, en_doc, "en")
    )
    fr_checkbox_groups = (
        _repeated_checkbox_groups(fr_doc, "fr")
        + _exclusive_checkbox_groups(database, fr_doc, "fr")
    )
    en_groups_by_line: dict[str, list[dict[str, Any]]] = defaultdict(list)
    fr_groups_by_line: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in en_checkbox_groups:
        en_groups_by_line[item["printed_identifier"]].append(item)
    for item in fr_checkbox_groups:
        fr_groups_by_line[item["printed_identifier"]].append(item)
    repeated_group_pairs = []
    consumed_group_paths: set[str] = set()
    for line in sorted(set(en_groups_by_line) & set(fr_groups_by_line)):
        en_groups, fr_groups = en_groups_by_line[line], fr_groups_by_line[line]
        if len(en_groups) != 1 or len(fr_groups) != 1:
            continue
        en_group, fr_group = en_groups[0], fr_groups[0]
        consumed_group_paths.update({
            *(_bilingual_xfa_path_key(path) for path in en_group.get("template_paths", [en_group["template_path"]])),
            *(_bilingual_xfa_path_key(path) for path in fr_group.get("template_paths", [fr_group["template_path"]])),
        })

        def public_group(group: dict[str, Any]) -> dict[str, Any]:
            value_type = group.get("value_type", "multi_enum")
            return {
                "candidate_id": group["candidate_id"],
                "field_index": group["field_index"],
                "template_path": group["template_path"],
                "input_type": value_type, "control_type": "checkboxGroup",
                "accessible_label": group["description_candidate"],
                "candidate_role": "xfa_ui_control_candidate",
                "candidate_role_method": "ordered_repeated_checkbox_group_v1",
                "binding_status_candidate": "repeated_checkbox_group_candidate",
                "binding_status_method": "indexed_native_checkbox_widgets_v1",
                "printed_identifier": line, "identifier_kind": "line",
                "value_type_candidate": value_type,
                "value_type_method": "exclusive_checkbox_group_page_instruction_v1"
                if value_type == "enum" else "ordered_repeated_checkbox_group_v1",
                "options": [{key: value for key, value in option.items()
                             if key in {"option_index", "option_value", "option_label"}}
                            for option in group["options"]],
                "group_instances": group["options"],
                "widgets": [option["widget"] for option in group["options"]],
                "review_status": "review_required",
            }

        repeated_group_pairs.append({
            "path_match_key": f"line:{line}:repeated-checkbox-group",
            "pairing_status": "repeated_checkbox_group_requires_review",
            "pairing_basis": "ordered_repeated_checkbox_group",
            "english_candidate": public_group(en_group),
            "french_candidate": public_group(fr_group),
            "review_status": "review_required", "semantic_equivalence_asserted": False,
        })
    if consumed_group_paths:
        pairs = [pair for pair in pairs if pair["path_match_key"] not in consumed_group_paths]
        pairs.extend(repeated_group_pairs)

    # Exact paths are the strongest bilingual join. When localized editions
    # rename a unique field path, a unique printed identifier + type can still
    # produce a review-only pair. Ambiguous repeated identifiers remain queued.
    en_unmatched: dict[tuple[str, str, str], list[tuple[dict[str, Any], dict[str, Any]]]] = defaultdict(list)
    fr_unmatched: dict[tuple[str, str, str], list[tuple[dict[str, Any], dict[str, Any]]]] = defaultdict(list)
    for pair in pairs:
        if pair["pairing_status"] != "missing_path_counterpart":
            continue
        for language, candidate, output in (
            ("en", pair["english_candidate"], en_unmatched),
            ("fr", pair["french_candidate"], fr_unmatched),
        ):
            if candidate is None:
                continue
            if (candidate["candidate_role"] != "xfa_ui_control_candidate"
                    or candidate.get("binding_status_candidate") not in {
                        "candidate", "native_candidate", "shared_candidate", "choice_candidate",
                        "choice_list_candidate",
                    }
                    or not candidate.get("printed_identifier")
                    or not candidate.get("value_type_candidate")
                    or not candidate.get("accessible_label")):
                continue
            key = (candidate.get("identifier_kind") or "printed_identifier",
                   candidate["printed_identifier"], candidate["value_type_candidate"])
            output[key].append((pair, candidate))
    fallback_pairs = []
    fallback_removed = set()
    for key in sorted(set(en_unmatched) & set(fr_unmatched)):
        en_values, fr_values = en_unmatched[key], fr_unmatched[key]
        if len(en_values) != 1 or len(fr_values) != 1:
            continue
        en_pair, en_candidate = en_values[0]
        fr_pair, fr_candidate = fr_values[0]
        fallback_removed.update((id(en_pair), id(fr_pair)))
        fallback_pairs.append({
            # Keep the English source path as a stable occurrence-order key;
            # pairing_basis records that French aligned by identifier/type.
            "path_match_key": str(en_candidate.get("template_path") or "").casefold(),
            "pairing_status": "unique_printed_identifier_match_requires_review",
            "pairing_basis": "unique_printed_identifier_and_type",
            "english_candidate": en_candidate, "french_candidate": fr_candidate,
            "review_status": "review_required", "semantic_equivalence_asserted": False,
        })
    if fallback_removed:
        pairs = [pair for pair in pairs if id(pair) not in fallback_removed]
        pairs.extend(fallback_pairs)

    # Some editions add a localized wrapper table around the same numbered
    # table. Pair only row/cell suffixes that are unique in each language;
    # these remain review suggestions rather than asserted semantic matches.
    en_table_suffixes: dict[str, list[tuple[dict[str, Any], dict[str, Any]]]] = defaultdict(list)
    fr_table_suffixes: dict[str, list[tuple[dict[str, Any], dict[str, Any]]]] = defaultdict(list)
    for pair in pairs:
        if pair["pairing_status"] != "missing_path_counterpart":
            continue
        for candidate, output in (
            (pair["english_candidate"], en_table_suffixes),
            (pair["french_candidate"], fr_table_suffixes),
        ):
            if candidate is None or candidate.get("candidate_role") != "xfa_ui_control_candidate":
                continue
            if candidate.get("binding_status_candidate") not in {
                "candidate", "native_candidate", "shared_candidate", "choice_candidate",
                "choice_list_candidate",
            }:
                continue
            table_suffix = _bilingual_xfa_table_row_suffix(
                str(candidate.get("template_path") or "")
            )
            if table_suffix:
                output[table_suffix].append((pair, candidate))
    table_suffix_pairs = []
    table_suffix_removed = set()
    for suffix in sorted(set(en_table_suffixes) & set(fr_table_suffixes)):
        en_values, fr_values = en_table_suffixes[suffix], fr_table_suffixes[suffix]
        if len(en_values) != 1 or len(fr_values) != 1:
            continue
        en_pair, en_candidate = en_values[0]
        fr_pair, fr_candidate = fr_values[0]
        table_suffix_removed.update((id(en_pair), id(fr_pair)))
        if en_candidate.get("value_type_candidate") != fr_candidate.get("value_type_candidate"):
            pairing_status = "path_value_type_conflict"
        elif ((en_candidate.get("printed_identifier") or None)
              != (fr_candidate.get("printed_identifier") or None)):
            pairing_status = "path_printed_identifier_conflict"
        else:
            pairing_status = "unique_xfa_component_alias_match_requires_review"
        table_suffix_pairs.append({
            "path_match_key": suffix,
            "pairing_status": pairing_status,
            "pairing_basis": "unique_bilingual_table_row_suffix",
            "english_candidate": en_candidate,
            "french_candidate": fr_candidate,
            "review_status": "review_required",
            "semantic_equivalence_asserted": False,
        })
    if table_suffix_removed:
        pairs = [pair for pair in pairs if id(pair) not in table_suffix_removed]
        pairs.extend(table_suffix_pairs)

    result = {
        "contract_version": "1", "operation": "suggest_bilingual_xfa_pairs",
        "form_id": en_form, "english_sha256": english_sha256,
        "french_sha256": french_sha256,
        "pairing_method": BILINGUAL_XFA_PAIRING_METHOD,
        "review_required": True,
        "english_field_count": len(en_doc["fields"]),
        "french_field_count": len(fr_doc["fields"]), "pair_count": len(pairs), "pairs": pairs,
        "counts": {
            "unique_xfa_path_match_requires_review": sum(
                item["pairing_status"] == "unique_xfa_path_match_requires_review"
                for item in pairs
            ),
            "unique_xfa_component_alias_match_requires_review": sum(
                item["pairing_status"] == "unique_xfa_component_alias_match_requires_review"
                for item in pairs
            ),
            "path_printed_identifier_conflict": sum(
                item["pairing_status"] == "path_printed_identifier_conflict" for item in pairs
            ),
            "path_value_type_conflict": sum(
                item["pairing_status"] == "path_value_type_conflict" for item in pairs
            ),
            "ambiguous_normalized_path": sum(
                item["pairing_status"] == "ambiguous_normalized_path" for item in pairs
            ),
            "missing_path_counterpart": sum(
                item["pairing_status"] == "missing_path_counterpart" for item in pairs
            ),
            "no_recognized_ui_control": sum(
                item["pairing_status"] == "no_recognized_ui_control" for item in pairs
            ),
            "runtime_binding_unavailable": sum(
                item["pairing_status"] == "runtime_binding_unavailable" for item in pairs
            ),
            "unique_printed_identifier_match_requires_review": sum(
                item["pairing_status"] == "unique_printed_identifier_match_requires_review"
                for item in pairs
            ),
            "unique_printed_option_identifier_match_requires_review": sum(
                item["pairing_status"] == "unique_printed_option_identifier_match_requires_review"
                for item in pairs
            ),
            "repeated_checkbox_group_requires_review": sum(
                item["pairing_status"] == "repeated_checkbox_group_requires_review"
                for item in pairs
            ),
        },
        "semantic_mapping_created": False,
    }
    schema = json.loads(
        Path(__file__).with_name("schemas").joinpath("bilingual-xfa-pairs.schema.json")
        .read_text(encoding="utf-8")
    )
    Draft202012Validator(schema).validate(result)
    return result


def persist_bilingual_xfa_pair_report(
    database: str | Path, report: dict[str, Any],
) -> dict[str, Any]:
    """Persist review-only bilingual pair relationships and their source evidence."""
    if (report.get("operation") != "suggest_bilingual_xfa_pairs"
            or report.get("contract_version") != "1"
            or report.get("semantic_mapping_created") is not False
            or report.get("review_required") is not True):
        raise ValueError("only review-required bilingual XFA pair reports can be persisted")
    hashes = (report.get("english_sha256"), report.get("french_sha256"))
    if any(not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{64}", value)
           for value in hashes):
        raise ValueError("bilingual pair report must contain valid English and French PDF hashes")
    pairs = report.get("pairs")
    if not isinstance(pairs, list) or len(pairs) != report.get("pair_count"):
        raise ValueError("bilingual pair report has inconsistent pair count")
    serialized = json.dumps(report, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    report_hash = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
    run_material = "\0".join((hashes[0], hashes[1], str(report.get("pairing_method", ""))))
    pair_run_id = hashlib.sha256(run_material.encode("utf-8")).hexdigest()

    with sqlite3.connect(database) as db:
        db.execute("PRAGMA foreign_keys=ON")
        _ensure_schema(db)
        for language, digest in zip(("en", "fr"), hashes):
            document = db.execute(
                "SELECT source_form_id,detected_form_id,source_language "
                "FROM intake_documents WHERE sha256=?", (digest,),
            ).fetchone()
            if (document is None or document[2] != language
                    or (document[0] or document[1]) != report.get("form_id")):
                raise ValueError(f"{language} source identity does not match bilingual pair report")
        with db:
            db.execute(
                "INSERT INTO intake_bilingual_xfa_pair_runs(" 
                "pair_run_id,form_id,english_sha256,french_sha256,pairing_method,pair_count," 
                "report_json_sha256) VALUES(?,?,?,?,?,?,?) "
                "ON CONFLICT(pair_run_id) DO UPDATE SET "
                "pair_count=excluded.pair_count,report_json_sha256=excluded.report_json_sha256, "
                "created_at=CURRENT_TIMESTAMP",
                (pair_run_id, report["form_id"], hashes[0], hashes[1],
                 report["pairing_method"], len(pairs), report_hash),
            )
            db.execute(
                "DELETE FROM intake_bilingual_xfa_pairs WHERE pair_run_id=?", (pair_run_id,),
            )
            for pair_index, pair in enumerate(pairs):
                values = []
                for language, digest, key in (
                    ("en", hashes[0], "english_candidate"),
                    ("fr", hashes[1], "french_candidate"),
                ):
                    candidate = pair.get(key)
                    candidate_id = candidate.get("candidate_id") if candidate else None
                    values.extend((digest if candidate_id else None, candidate_id))
                db.execute(
                    "INSERT INTO intake_bilingual_xfa_pairs(" 
                    "pair_run_id,pair_index,path_match_key,pairing_status,pairing_basis," 
                    "english_sha256,english_candidate_id,french_sha256,french_candidate_id," 
                    "review_status,semantic_equivalence_asserted,pair_evidence_json) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?,0,?)",
                    (pair_run_id, pair_index, pair["path_match_key"], pair["pairing_status"],
                     pair["pairing_basis"], *values, "review_required",
                     json.dumps(pair, ensure_ascii=False, sort_keys=True)),
                )
        stored = db.execute(
            "SELECT COUNT(*) FROM intake_bilingual_xfa_pairs WHERE pair_run_id=?",
            (pair_run_id,),
        ).fetchone()[0]
        if stored != len(pairs):
            raise ValueError("persisted bilingual pair report is incomplete")
    return {
        "pair_run_id": pair_run_id, "pair_count": stored,
        "report_json_sha256": report_hash, "review_required": True,
        "semantic_mapping_created": False,
    }


def suggest_bilingual_xfa_index_pairs(
    database: str | Path,
    *,
    form_ids: list[str] | None = None,
    limit: int | None = None,
) -> dict[str, Any]:
    """Build persisted review-only XFA pairs for unambiguous indexed language pairs."""
    if form_ids is not None:
        if (not form_ids or any(not isinstance(value, str) or not value.strip()
                                for value in form_ids)
                or len(set(form_ids)) != len(form_ids)):
            raise ValueError("form_ids must be a non-empty list of unique non-empty strings")
        form_ids = [value.strip() for value in form_ids]
        if len(set(form_ids)) != len(form_ids):
            raise ValueError("form_ids must be a non-empty list of unique non-empty strings")
    if limit is not None and (not isinstance(limit, int) or isinstance(limit, bool) or limit <= 0):
        raise ValueError("limit must be a positive integer")
    if form_ids is None and limit is None:
        raise ValueError("supply explicit form_ids or a positive limit")

    with sqlite3.connect(database) as db:
        _ensure_schema(db)
        rows = db.execute(
            "SELECT DISTINCT d.form_id,d.language,d.artifact_sha256,i.has_xfa "
            "FROM intake_discoveries d LEFT JOIN intake_documents i "
            "ON i.sha256=d.artifact_sha256 WHERE d.status='intake_complete' "
            "AND d.language IN ('en','fr') AND d.artifact_sha256 IS NOT NULL "
            "ORDER BY d.form_id,d.language,d.artifact_sha256"
        ).fetchall()
        current_runs: dict[tuple[str, str, str], dict[str, Any]] = {}
        for row in db.execute(
            "SELECT r.form_id,r.english_sha256,r.french_sha256,r.pair_run_id,r.pair_count,"
            "p.pairing_status,count(p.pair_index) FROM intake_bilingual_xfa_pair_runs r "
            "LEFT JOIN intake_bilingual_xfa_pairs p USING(pair_run_id) "
            "WHERE r.pairing_method=? GROUP BY r.pair_run_id,p.pairing_status",
            (BILINGUAL_XFA_PAIRING_METHOD,),
        ):
            key = (str(row[0]), str(row[1]), str(row[2]))
            current = current_runs.setdefault(key, {
                "pair_run_id": str(row[3]), "pair_count": int(row[4]),
                "pairing_status_counts": {},
            })
            if row[5] is not None:
                current["pairing_status_counts"][str(row[5])] = int(row[6])

    grouped: dict[str, dict[str, dict[str, bool]]] = defaultdict(lambda: {"en": {}, "fr": {}})
    for form_id, language, digest, has_xfa in rows:
        grouped[str(form_id)][str(language)][str(digest)] = bool(has_xfa)
    selected_ids = form_ids if form_ids is not None else sorted(grouped)
    if limit is not None:
        selected_ids = selected_ids[:limit]

    summaries: list[dict[str, Any]] = []
    pairing_status_counts: dict[str, int] = defaultdict(int)
    persisted_pair_count = 0
    persisted_form_count = 0
    for form_id in selected_ids:
        languages = grouped.get(form_id, {"en": {}, "fr": {}})
        english_hashes = sorted(languages["en"])
        french_hashes = sorted(languages["fr"])
        row: dict[str, Any] = {
            "form_id": form_id, "english_sha256": None, "french_sha256": None,
            "status": "not_found", "pair_run_id": None, "pair_count": 0,
            "pairing_status_counts": {},
        }
        if not languages["en"] or not languages["fr"]:
            row["status"] = "missing_language_pdf"
        elif len(english_hashes) != 1 or len(french_hashes) != 1:
            row["status"] = "ambiguous_pdf_selection"
        else:
            english_sha256, french_sha256 = english_hashes[0], french_hashes[0]
            row["english_sha256"], row["french_sha256"] = english_sha256, french_sha256
            if english_sha256 == french_sha256:
                row["status"] = "shared_pdf_across_languages"
            elif not languages["en"][english_sha256] or not languages["fr"][french_sha256]:
                row["status"] = "not_xfa"
            elif (form_id, english_sha256, french_sha256) in current_runs:
                row["status"] = "already_current"
                row.update(current_runs[(form_id, english_sha256, french_sha256)])
            else:
                try:
                    report = suggest_bilingual_xfa_pairs(database, english_sha256, french_sha256)
                    persisted = persist_bilingual_xfa_pair_report(database, report)
                    row.update(
                        status="pair_report_persisted", pair_run_id=persisted["pair_run_id"],
                        pair_count=report["pair_count"],
                        pairing_status_counts=report["counts"],
                    )
                    persisted_form_count += 1
                    persisted_pair_count += report["pair_count"]
                    for status, count in report["counts"].items():
                        pairing_status_counts[status] += count
                except Exception as exc:
                    row["status"] = "pairing_failed"
                    row["error"] = f"{type(exc).__name__}: {exc}"
        summaries.append(row)

    result = {
        "contract_version": "1", "operation": "suggest_bilingual_xfa_index_pairs",
        "pairing_method": BILINGUAL_XFA_PAIRING_METHOD,
        "review_required": True, "semantic_mapping_created": False,
        "form_count": len(summaries), "persisted_form_count": persisted_form_count,
        "persisted_pair_count": persisted_pair_count,
        "pairing_status_counts": dict(sorted(pairing_status_counts.items())),
        "status_counts": dict(sorted({
            status: sum(row["status"] == status for row in summaries)
            for status in {row["status"] for row in summaries}
        }.items())),
        "forms": summaries,
    }
    schema_path = Path(__file__).with_name("schemas").joinpath(
        "bilingual-xfa-index-pairs.schema.json",
    )
    Draft202012Validator(json.loads(schema_path.read_text(encoding="utf-8"))).validate(result)
    return result


def _load_persisted_bilingual_xfa_pair_report(
    database: str | Path, form_id: str, english_sha256: str, french_sha256: str,
) -> dict[str, Any]:
    """Rebuild and integrity-check the crosswalk stored for one indexed PDF pair."""
    with sqlite3.connect(database) as db:
        db.row_factory = sqlite3.Row
        run = db.execute(
            "SELECT pair_run_id,pairing_method,pair_count,report_json_sha256 "
            "FROM intake_bilingual_xfa_pair_runs WHERE form_id=? AND english_sha256=? "
            "AND french_sha256=? AND pairing_method=?",
            (form_id, english_sha256, french_sha256, BILINGUAL_XFA_PAIRING_METHOD),
        ).fetchone()
        if run is None:
            raise ValueError(f"no persisted bilingual XFA pair report for {form_id}")
        pairs = [json.loads(row[0]) for row in db.execute(
            "SELECT pair_evidence_json FROM intake_bilingual_xfa_pairs "
            "WHERE pair_run_id=? ORDER BY pair_index", (run["pair_run_id"],),
        )]
        field_counts = {
            language: int(db.execute(
                "SELECT count(*) FROM intake_xfa_fields WHERE sha256=?",
                (digest,),
            ).fetchone()[0])
            for language, digest in (("en", english_sha256), ("fr", french_sha256))
        }
        status_schema = json.loads(Path(__file__).with_name("schemas").joinpath(
            "bilingual-xfa-pairs.schema.json",
        ).read_text(encoding="utf-8"))
        statuses = status_schema["properties"]["pairs"]["items"]["properties"][
            "pairing_status"]["enum"]
        counts = {status: 0 for status in statuses}
        for pair in pairs:
            counts[pair["pairing_status"]] += 1
        report = {
            "contract_version": "1", "operation": "suggest_bilingual_xfa_pairs",
            "form_id": form_id, "english_sha256": english_sha256,
            "french_sha256": french_sha256,
            "pairing_method": run["pairing_method"], "review_required": True,
            "english_field_count": field_counts["en"],
            "french_field_count": field_counts["fr"],
            "pair_count": int(run["pair_count"]), "pairs": pairs,
            "counts": counts, "semantic_mapping_created": False,
        }
        serialized = json.dumps(report, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        if (len(pairs) != int(run["pair_count"])
                or hashlib.sha256(serialized.encode("utf-8")).hexdigest()
                != run["report_json_sha256"]):
            raise ValueError(f"persisted bilingual XFA pair report failed integrity check for {form_id}")
    schema_path = Path(__file__).with_name("schemas").joinpath("bilingual-xfa-pairs.schema.json")
    Draft202012Validator(json.loads(schema_path.read_text(encoding="utf-8"))).validate(report)
    return report


def draft_bilingual_xfa_index_mappings(
    database: str | Path,
    output_dir: str | Path,
    *,
    form_ids: list[str] | None = None,
    limit: int | None = None,
    edition_ids: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Create and persist review-only bilingual mapping drafts from indexed PDFs."""
    if edition_ids is not None and (
        not isinstance(edition_ids, dict)
        or any(not isinstance(key, str) or not key.strip()
               or not isinstance(value, str) or not value.strip()
               for key, value in edition_ids.items())
    ):
        raise ValueError("edition_ids must map non-empty form IDs to non-empty edition IDs")
    pairing = suggest_bilingual_xfa_index_pairs(
        database, form_ids=form_ids, limit=limit,
    )
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    total_fields = 0
    total_localizations = 0
    total_unresolved = 0
    persisted_count = 0
    for indexed in pairing["forms"]:
        row: dict[str, Any] = {
            "form_id": indexed["form_id"],
            "english_sha256": indexed.get("english_sha256"),
            "french_sha256": indexed.get("french_sha256"),
            "edition_id": None, "status": indexed["status"],
            "proposal_set_id": None, "proposal_candidate_count": 0,
            "localized_candidate_count": 0, "unresolved_pair_count": 0,
            "draft_path": None,
        }
        if indexed["status"] not in {"already_current", "pair_report_persisted"}:
            rows.append(row)
            continue
        form_id = indexed["form_id"]
        en_hash, fr_hash = indexed["english_sha256"], indexed["french_sha256"]
        edition_id = (edition_ids or {}).get(form_id)
        if edition_id is None:
            edition_fingerprint = hashlib.sha256(
                f"{en_hash}\0{fr_hash}".encode("utf-8"),
            ).hexdigest()[:16]
            edition_id = f"{form_id}-indexed-{edition_fingerprint}"
        row["edition_id"] = edition_id
        try:
            crosswalk = _load_persisted_bilingual_xfa_pair_report(
                database, form_id, en_hash, fr_hash,
            )
            draft = draft_bilingual_xfa_mappings(crosswalk, edition_id)
            draft_path = destination / f"{re.sub(r'[^A-Za-z0-9._-]+', '_', form_id)}.draft.json"
            serialized = json.dumps(draft, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
            draft_path.write_text(serialized, encoding="utf-8")
            persisted = persist_bilingual_xfa_mapping_draft(database, draft)
            row.update(
                status="draft_persisted", proposal_set_id=persisted["proposal_set_id"],
                proposal_candidate_count=persisted["proposal_candidate_count"],
                localized_candidate_count=persisted["localized_candidate_count"],
                unresolved_pair_count=len(draft["unresolved_pairs"]),
                draft_path=str(draft_path),
            )
            persisted_count += 1
            total_fields += persisted["proposal_candidate_count"]
            total_localizations += persisted["localized_candidate_count"]
            total_unresolved += len(draft["unresolved_pairs"])
        except Exception as exc:
            row["status"] = "draft_failed"
            row["error"] = f"{type(exc).__name__}: {exc}"
        rows.append(row)

    status_counts = {
        status: sum(row["status"] == status for row in rows)
        for status in sorted({row["status"] for row in rows})
    }
    result = {
        "contract_version": "1", "operation": "draft_bilingual_xfa_index_mappings",
        "pairing_method": BILINGUAL_XFA_PAIRING_METHOD,
        "form_count": len(rows), "persisted_draft_count": persisted_count,
        "proposal_candidate_count": total_fields,
        "localized_candidate_count": total_localizations,
        "unresolved_pair_count": total_unresolved,
        "review_required": True, "semantic_mapping_created": False,
        "applicable_to_ingest": False,
        "status_counts": status_counts, "forms": rows,
    }
    schema_path = Path(__file__).with_name("schemas").joinpath(
        "bilingual-xfa-index-mappings.schema.json",
    )
    Draft202012Validator(json.loads(schema_path.read_text(encoding="utf-8"))).validate(result)
    return result


def _public_xfa_candidate(field: dict[str, Any]) -> dict[str, Any]:
    return {
        key: field.get(key) for key in (
            "candidate_id", "field_index", "template_path", "field_name", "input_type",
            "control_type", "format_picture", "accessible_label", "label_method",
            "description_candidate", "description_method",
            "candidate_role", "candidate_role_method",
            "binding_status_candidate", "binding_status_method",
            "printed_identifier", "printed_option_identifier", "identifier_kind", "value_type_candidate",
            "value_type_method", "fill_instruction_candidate", "instruction_method",
            "dataset_path_candidate", "dataset_match_status", "options", "control_states",
            "widgets", "review_status",
        )
    }


def draft_bilingual_xfa_mappings(
    crosswalk: dict[str, Any], edition_id: str, identifier_kind: str = "line",
) -> dict[str, Any]:
    """Draft localized proposals for aligned XFA fields with sourced types and evidence."""
    if crosswalk.get("operation") != "suggest_bilingual_xfa_pairs":
        raise ValueError("input is not a bilingual XFA-pair report")
    if not edition_id.strip() or not identifier_kind.strip():
        raise ValueError("edition ID and identifier kind must not be empty")
    allowed_types = {
        "decimal", "integer", "percentage", "text", "boolean", "enum", "date", "identifier",
        "multi_enum",
    }
    occurrences_by_path: dict[str, int] = {}
    paths_by_identifier: dict[str, list[str]] = defaultdict(list)
    for pair in crosswalk["pairs"]:
        en, fr = pair["english_candidate"], pair["french_candidate"]
        if (pair["pairing_status"] in {
                    "unique_xfa_path_match_requires_review",
                    "unique_xfa_component_alias_match_requires_review",
                    "path_value_type_conflict",
                    "runtime_binding_unavailable",
                    "unique_printed_identifier_match_requires_review",
                }
                and en and fr and en.get("printed_identifier")
                and en.get("printed_identifier") == fr.get("printed_identifier")
                and en.get("candidate_role") == "xfa_ui_control_candidate"
                and fr.get("candidate_role") == "xfa_ui_control_candidate"):
            paths_by_identifier[en["printed_identifier"]].append(pair["path_match_key"])
    for paths in paths_by_identifier.values():
        for occurrence, path in enumerate(sorted(paths)):
            occurrences_by_path[path] = occurrence

    mappings, unresolved = [], []
    for pair in sorted(crosswalk["pairs"], key=lambda item: item["path_match_key"]):
        en, fr = pair["english_candidate"], pair["french_candidate"]
        if pair["pairing_status"] == "repeated_checkbox_group_requires_review":
            if en is None or fr is None:
                unresolved.append({
                    "path_match_key": pair["path_match_key"],
                    "printed_identifier_candidates": {
                        "en": en.get("printed_identifier") if en else None,
                        "fr": fr.get("printed_identifier") if fr else None,
                    },
                    "occurrence_candidate": 0,
                    "status": "incomplete_repeated_checkbox_group",
                })
                continue
            en_options, fr_options = en.get("options", []), fr.get("options", [])
            expected_count = len(en_options)
            value_type = en.get("value_type_candidate", "multi_enum")
            expected_values = [item.get("option_value") for item in en_options]
            valid_values = (
                len(expected_values) >= 2
                and all(isinstance(value, str) and value for value in expected_values)
                and len(expected_values) == len(set(expected_values))
            )
            if value_type == "multi_enum":
                valid_values = valid_values and expected_values == [
                    str(index) for index in range(1, expected_count + 1)
                ]
            if (en.get("printed_identifier") != fr.get("printed_identifier")
                    or not valid_values or len(fr_options) != expected_count
                    or [item.get("option_value") for item in fr_options] != expected_values
                    or fr.get("value_type_candidate", "multi_enum") != value_type
                    or any(not item.get("option_label") for item in [*en_options, *fr_options])):
                unresolved.append({
                    "path_match_key": pair["path_match_key"],
                    "printed_identifier_candidates": {
                        "en": en.get("printed_identifier"),
                        "fr": fr.get("printed_identifier"),
                    },
                    "occurrence_candidate": 0,
                    "status": "inconsistent_repeated_checkbox_group_options",
                })
                continue
            identifier = en["printed_identifier"]
            field_id = f"{crosswalk['form_id']}:{edition_id}:{identifier_kind}:{identifier}:0:{value_type}"
            for language, candidate in (("en", en), ("fr", fr)):
                mappings.append({
                    "language": language, "edition_id": edition_id,
                    "candidate_id": candidate["candidate_id"],
                    "field_id_candidate": field_id,
                    "identifier_kind_candidate": identifier_kind,
                    "printed_identifier": identifier, "field_key_candidate": None,
                    "occurrence_candidate": 0,
                    "value_type_candidate": value_type,
                    "description_candidate": candidate["accessible_label"],
                    "filling_instruction_candidate": None,
                    "control_states_candidate": [],
                    "source_evidence": {
                        "source_sha256": crosswalk[
                            "english_sha256" if language == "en" else "french_sha256"
                        ],
                        "field_index": candidate["field_index"],
                        "template_path": candidate["template_path"],
                        "accessible_label": candidate.get("accessible_label"),
                        "input_type": value_type, "control_type": "checkboxGroup",
                        "candidate_role": candidate["candidate_role"],
                        "candidate_role_method": candidate["candidate_role_method"],
                        "binding_status_candidate": candidate["binding_status_candidate"],
                        "binding_status_method": candidate["binding_status_method"],
                        "value_type_method": candidate.get("value_type_method", "ordered_repeated_checkbox_group_v1"),
                        "bilingual_pairing_basis": "ordered_repeated_checkbox_group",
                        "bilingual_pair_match_key": pair["path_match_key"],
                        "options": candidate["options"],
                        "widgets": candidate["widgets"],
                        "group_instances": candidate["group_instances"],
                    },
                    "review_status": "review_required",
                })
            continue
        if (en is not None and fr is not None
                and (en.get("candidate_role") != "xfa_ui_control_candidate"
                     or fr.get("candidate_role") != "xfa_ui_control_candidate")):
            unresolved.append({
                "path_match_key": pair["path_match_key"],
                "printed_identifier_candidates": {
                    "en": en.get("printed_identifier"),
                    "fr": fr.get("printed_identifier"),
                },
                "occurrence_candidate": None,
                "status": "no_recognized_ui_control",
                "candidate_roles": {
                    "en": en.get("candidate_role"), "fr": fr.get("candidate_role"),
                },
            })
            continue
        if (pair["pairing_status"] not in {
                "unique_xfa_path_match_requires_review",
                "unique_xfa_component_alias_match_requires_review",
                "unique_printed_identifier_match_requires_review",
            }
                or en is None or fr is None):
            unresolved.append({
                "path_match_key": pair["path_match_key"],
                "printed_identifier_candidates": {
                    "en": en.get("printed_identifier") if en else None,
                    "fr": fr.get("printed_identifier") if fr else None,
                },
                "occurrence_candidate": occurrences_by_path.get(pair["path_match_key"]),
                "status": pair["pairing_status"],
            })
            continue
        identifier = en.get("printed_identifier")
        value_type = en.get("value_type_candidate")
        identifier_label_cue = _bilingual_identifier_label_cue(
            en.get("accessible_label"), fr.get("accessible_label"),
        )
        if identifier_label_cue and en.get("input_type") in {"decimal", "text"}:
            value_type = "identifier"
        if (value_type not in allowed_types
                or en.get("value_type_candidate") != fr.get("value_type_candidate")
                or not en.get("accessible_label") or not fr.get("accessible_label")
                or identifier != fr.get("printed_identifier")):
            unresolved.append({
                "path_match_key": pair["path_match_key"],
                "printed_identifier_candidates": {
                    "en": identifier, "fr": fr.get("printed_identifier"),
                },
                "occurrence_candidate": occurrences_by_path.get(pair["path_match_key"]),
                "status": "missing_identifier_type_or_localized_label",
            })
            continue
        if identifier:
            occurrence = occurrences_by_path[pair["path_match_key"]]
            field_identity_kind = identifier_kind
            field_key = None
            field_id = (f"{crosswalk['form_id']}:{edition_id}:{identifier_kind}:"
                        f"{identifier}:{occurrence}:{value_type}")
        else:
            occurrence = 0
            field_identity_kind = "field_key"
            field_key = pair["path_match_key"]
            key_digest = hashlib.sha256(field_key.encode("utf-8")).hexdigest()[:20]
            field_id = f"{crosswalk['form_id']}:{edition_id}:field_key:{key_digest}:0:{value_type}"
        pairing_basis = pair.get("pairing_basis", "casefolded_exact_xfa_path")
        for language, candidate in (("en", en), ("fr", fr)):
            mappings.append({
                "language": language, "edition_id": edition_id,
                "candidate_id": candidate["candidate_id"],
                "field_id_candidate": field_id,
                "identifier_kind_candidate": field_identity_kind,
                "printed_identifier": identifier, "field_key_candidate": field_key,
                "occurrence_candidate": occurrence,
                "value_type_candidate": value_type,
                "description_candidate": (
                    candidate.get("description_candidate") or candidate["accessible_label"]
                ),
                "filling_instruction_candidate": candidate["fill_instruction_candidate"],
                "control_states_candidate": candidate["control_states"],
                "source_evidence": {
                    "source_sha256": crosswalk[
                        "english_sha256" if language == "en" else "french_sha256"
                    ],
                    "field_index": candidate.get("field_index"),
                    "template_path": candidate.get("template_path"),
                    "accessible_label": candidate.get("accessible_label"),
                    "input_type": candidate.get("input_type"),
                    "control_type": candidate.get("control_type"),
                    "candidate_role": candidate.get("candidate_role"),
                    "candidate_role_method": candidate.get("candidate_role_method"),
                    "binding_status_candidate": candidate.get("binding_status_candidate"),
                    "binding_status_method": candidate.get("binding_status_method"),
                    "value_type_method": (
                        "bilingual_localized_identifier_label_cues_v1"
                        if identifier_label_cue else candidate.get("value_type_method")
                    ),
                    "description_method": candidate.get("description_method"),
                    "bilingual_pairing_basis": pairing_basis,
                    "bilingual_pair_match_key": pair["path_match_key"],
                    "options": candidate.get("options", []),
                    "widgets": candidate.get("widgets", []),
                },
                "review_status": "review_required",
            })
    result = {
        "contract_version": "1", "operation": "draft_bilingual_xfa_mappings",
        "form_id": crosswalk["form_id"], "edition_id": edition_id,
        "source_hashes": {"en": crosswalk["english_sha256"], "fr": crosswalk["french_sha256"]},
        "review_required": True, "semantic_mapping_created": False,
        "applicable_to_ingest": False, "mapping_candidate_count": len(mappings),
        "mapping_candidates": mappings, "unresolved_pairs": unresolved,
    }
    schema = json.loads(
        Path(__file__).with_name("schemas").joinpath("bilingual-xfa-mapping-draft.schema.json")
        .read_text(encoding="utf-8")
    )
    Draft202012Validator(schema).validate(result)
    return result


def build_bilingual_xfa_fill_request(
    draft: dict[str, Any], language: str, field_values: dict[str, str],
) -> dict[str, Any]:
    """Resolve reviewed semantic field IDs to hash-pinned generic candidate IDs."""
    if draft.get("operation") != "draft_bilingual_xfa_mappings":
        raise ValueError("input is not a bilingual XFA mapping draft")
    if (draft.get("contract_version") != "1" or draft.get("review_required") is not True
            or draft.get("semantic_mapping_created") is not False
            or draft.get("applicable_to_ingest") is not False):
        raise ValueError("mapping draft must remain a review-required, non-applicable contract")
    if language not in {"en", "fr"}:
        raise ValueError("language must be en or fr")
    if not isinstance(field_values, dict) or not field_values:
        raise ValueError("field values must be a non-empty object")
    if any(not isinstance(key, str) or not key for key in field_values):
        raise ValueError("field value keys must be non-empty field IDs")
    if any(not isinstance(value, str) for value in field_values.values()):
        raise ValueError("generic PDF fill values must be strings")
    source_hash = draft.get("source_hashes", {}).get(language)
    if not isinstance(source_hash, str) or not re.fullmatch(r"[a-f0-9]{64}", source_hash):
        raise ValueError(f"mapping draft has no valid {language} source hash")

    candidates: dict[str, dict[str, Any]] = {}
    for candidate in draft.get("mapping_candidates", []):
        if candidate.get("language") != language:
            continue
        field_id = candidate.get("field_id_candidate")
        if not isinstance(field_id, str) or field_id in candidates:
            raise ValueError("mapping draft has missing or duplicate field IDs for this language")
        candidates[field_id] = candidate
    unknown = sorted(set(field_values) - set(candidates))
    if unknown:
        raise ValueError(f"field IDs are not writable mapping candidates for {language}: {unknown}")

    resolved: dict[str, str] = {}
    for field_id, value in field_values.items():
        candidate = candidates[field_id]
        evidence = candidate.get("source_evidence") or {}
        if evidence.get("source_sha256") != source_hash:
            raise ValueError(f"mapping candidate {field_id} is not pinned to the draft source hash")
        if evidence.get("candidate_role") != "xfa_ui_control_candidate":
            raise ValueError(f"mapping candidate {field_id} has no recognized XFA UI control")
        if evidence.get("binding_status_candidate") not in {
                "candidate", "native_candidate", "shared_candidate", "choice_candidate",
                "choice_list_candidate",
        }:
            raise ValueError(f"mapping candidate {field_id} is not supported by the generic XFA runtime")
        if candidate.get("review_status") != "review_required":
            raise ValueError(f"mapping candidate {field_id} has an unsupported review state")
        candidate_id = candidate.get("candidate_id")
        if not isinstance(candidate_id, str) or not candidate_id:
            raise ValueError(f"mapping candidate {field_id} has no intake candidate ID")
        if candidate_id in resolved:
            raise ValueError("multiple field IDs resolve to the same intake candidate")
        resolved[candidate_id] = value
    result = {
        "schema_version": "1", "template_sha256": source_hash, "values": resolved,
    }
    schema = json.loads(
        Path(__file__).with_name("schemas").joinpath("generic-intake-fill-request.schema.json")
        .read_text(encoding="utf-8")
    )
    Draft202012Validator(schema).validate(result)
    return result


def persist_bilingual_xfa_mapping_draft(
    database: str | Path, draft: dict[str, Any],
) -> dict[str, Any]:
    """Store a hash-pinned, review-only bilingual proposal set in generic intake SQLite."""
    if (draft.get("operation") != "draft_bilingual_xfa_mappings"
            or draft.get("contract_version") != "1"
            or draft.get("review_required") is not True
            or draft.get("semantic_mapping_created") is not False
            or draft.get("applicable_to_ingest") is not False):
        raise ValueError("only review-required, non-applicable bilingual mapping drafts can be persisted")
    hashes = draft.get("source_hashes") or {}
    if any(not isinstance(hashes.get(language), str)
           or not re.fullmatch(r"[a-f0-9]{64}", hashes[language]) for language in ("en", "fr")):
        raise ValueError("mapping draft must contain valid English and French PDF hashes")
    serialized = json.dumps(draft, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    proposal_set_id = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
    allowed_bindings = {
        "candidate", "native_candidate", "shared_candidate", "choice_candidate",
        "choice_list_candidate", "repeated_checkbox_group_candidate",
    }

    with sqlite3.connect(database) as db:
        db.execute("PRAGMA foreign_keys=ON")
        _ensure_schema(db)
        for language in ("en", "fr"):
            digest = hashes[language]
            document = db.execute(
                "SELECT source_form_id,detected_form_id,source_language "
                "FROM intake_documents WHERE sha256=?", (digest,),
            ).fetchone()
            if document is None:
                raise ValueError(f"{language} source PDF is absent from generic intake")
            if (document[0] or document[1]) != draft.get("form_id") or document[2] != language:
                raise ValueError(f"{language} source PDF identity does not match the mapping draft")

        mappings = draft.get("mapping_candidates")
        if not isinstance(mappings, list):
            raise ValueError("mapping draft candidates must be a list")
        candidates_by_field: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for candidate in mappings:
            candidates_by_field[str(candidate.get("field_id_candidate", ""))].append(candidate)
        refined_identifier_fields: set[str] = set()
        source_identifier_methods = {
            "xfa_code_column_label_v1", "xfa_receipt_number_label_v1",
            "xfa_certificate_number_label_v1", "xfa_business_number_format_and_label_v1",
            "xfa_business_number_label_v1",
            "xfa_input_type",
        }
        for field_id, candidates in candidates_by_field.items():
            if not any(item.get("value_type_candidate") == "identifier" for item in candidates):
                continue
            methods = {item.get("source_evidence", {}).get("value_type_method")
                       for item in candidates}
            if (len(candidates) != 2
                    or {item.get("language") for item in candidates} != {"en", "fr"}
                    or any(item.get("value_type_candidate") != "identifier" for item in candidates)):
                raise ValueError("identifier proposal must contain one English/French candidate pair")
            if len(methods) == 1 and next(iter(methods)) in source_identifier_methods:
                # These identifiers were classified from each source XFA label
                # and format picture during intake; later source-field checks
                # below must still confirm the stored type and exact field.
                continue
            if (methods != {"bilingual_localized_identifier_label_cues_v1"}
                    or not _bilingual_identifier_label_cue(
                        next(item["description_candidate"] for item in candidates if item["language"] == "en"),
                        next(item["description_candidate"] for item in candidates if item["language"] == "fr"),
                    )
                    or any(item.get("source_evidence", {}).get("input_type") not in {"decimal", "text"}
                           and item.get("source_evidence", {}).get("input_type") != "identifier"
                           for item in candidates)):
                raise ValueError(
                    "identifier type refinement requires recognized source or bilingual label evidence"
                )
            refined_identifier_fields.add(field_id)

        seen: dict[str, set[str]] = {"en": set(), "fr": set()}
        verified = []
        for candidate in mappings:
            language = candidate.get("language")
            evidence = candidate.get("source_evidence") or {}
            if language not in seen:
                raise ValueError("mapping candidate has an invalid language")
            digest = hashes[language]
            candidate_id = candidate.get("candidate_id")
            if (candidate.get("review_status") != "review_required"
                    or evidence.get("source_sha256") != digest
                    or evidence.get("candidate_role") != "xfa_ui_control_candidate"
                    or evidence.get("binding_status_candidate") not in allowed_bindings
                    or not candidate_id or candidate_id in seen[language]):
                raise ValueError("mapping candidate is not a unique, source-pinned writable review proposal")
            printed_identifier = candidate.get("printed_identifier")
            field_key = candidate.get("field_key_candidate")
            if (printed_identifier is None) == (field_key is None):
                raise ValueError("mapping candidate must have exactly one printed ID or stable field key")
            if printed_identifier is None:
                if (candidate.get("identifier_kind_candidate") != "field_key"
                        or evidence.get("bilingual_pair_match_key") != field_key):
                    raise ValueError("unprinted proposal field key does not match its bilingual source pair")
                key_digest = hashlib.sha256(field_key.encode("utf-8")).hexdigest()[:20]
                expected_id = (f"{draft['form_id']}:{draft['edition_id']}:field_key:"
                               f"{key_digest}:0:{candidate['value_type_candidate']}")
            else:
                if candidate.get("identifier_kind_candidate") == "field_key":
                    raise ValueError("printed proposal cannot use field_key identity")
                expected_id = (f"{draft['form_id']}:{draft['edition_id']}:"
                               f"{candidate['identifier_kind_candidate']}:{printed_identifier}:"
                               f"{candidate['occurrence_candidate']}:{candidate['value_type_candidate']}")
            if candidate.get("field_id_candidate") != expected_id:
                raise ValueError("mapping candidate field ID does not match its review identity")
            seen[language].add(candidate_id)
            row = db.execute(
                "SELECT c.source_kind,c.source_index,c.value_type_candidate,x.template_path,x.accessible_label,"
                "x.input_type,x.control_type,x.printed_identifier,x.control_states_json,"
                "c.value_type_method "
                "FROM intake_field_candidates c JOIN intake_xfa_fields x "
                "ON x.sha256=c.sha256 AND x.field_index=c.source_index "
                "WHERE c.sha256=? AND c.candidate_id=?",
                (digest, candidate_id),
            ).fetchone()
            localization = db.execute(
                "SELECT description_candidate,description_method FROM intake_field_localizations "
                "WHERE sha256=? AND candidate_id=? AND language=?",
                (digest, candidate_id, language),
            ).fetchone()
            expected_description = (
                localization[0] if localization and localization[0] is not None else row[4] if row else None
            )
            is_checkbox_group = (
                evidence.get("binding_status_candidate") == "repeated_checkbox_group_candidate"
            )
            if (row is None or row[0] != "xfa" or row[1] != evidence.get("field_index")
                    or (not is_checkbox_group and row[2] != candidate.get("value_type_candidate")
                        and not (candidate.get("field_id_candidate") in refined_identifier_fields
                                 and candidate.get("value_type_candidate") == "identifier"
                                 and row[2] in {"decimal", "text"}))
                    or row[3] != evidence.get("template_path")
                    or (not is_checkbox_group
                        and expected_description != candidate.get("description_candidate"))
                    or (not is_checkbox_group and localization and localization[0] is not None
                        and localization[1] != evidence.get("description_method"))
                    or (is_checkbox_group and (
                        row[5] != "boolean" or row[6] != "checkButton"
                        or not isinstance(evidence.get("group_instances"), list)
                        or len(evidence["group_instances"]) < 2
                        or row[4] != evidence["group_instances"][0].get("accessible_label")
                    ))
                    or (candidate.get("value_type_candidate") == "identifier"
                        and candidate.get("field_id_candidate") in refined_identifier_fields
                        and not _localized_identifier_label_cue(language, row[4]))
                    or (candidate.get("value_type_candidate") == "identifier"
                        and candidate.get("field_id_candidate") not in refined_identifier_fields
                        and row[9] != evidence.get("value_type_method"))):
                raise ValueError(f"mapping candidate {candidate_id} does not match its source XFA field")
            if is_checkbox_group:
                instances = evidence["group_instances"]
                options = evidence.get("options") or []
                expected_values = [str(item.get("option_value")) for item in options]
                if (len(instances) < 2
                        or len(instances) != len(options)
                        or [item.get("option_value") for item in instances] != expected_values
                        or len(expected_values) != len(set(expected_values))
                        or [item.get("option_label") for item in options]
                           != [item.get("option_label") for item in instances]
                        or instances[0].get("template_path") != evidence.get("template_path")):
                    raise ValueError("checkbox choices are not a complete ordered source group")
                for option_index, instance in enumerate(instances):
                    source_row = db.execute(
                        "SELECT c.source_index,c.value_type_candidate,x.template_path,x.accessible_label,"
                        "x.input_type,x.control_type,x.printed_identifier,x.control_states_json "
                        "FROM intake_field_candidates c JOIN intake_xfa_fields x "
                        "ON x.sha256=c.sha256 AND x.field_index=c.source_index "
                        "WHERE c.sha256=? AND c.candidate_id=? AND c.source_kind='xfa'",
                        (digest, instance.get("candidate_id")),
                    ).fetchone()
                    native_widgets = db.execute(
                        "SELECT c.field_name,c.field_type,c.page_index,c.x0,c.y0,c.x1,c.y1 "
                        "FROM intake_field_widgets w JOIN intake_controls c "
                        "ON c.sha256=w.sha256 AND c.control_index=w.control_index "
                        "WHERE w.sha256=? AND w.candidate_id=? ORDER BY c.control_index",
                        (digest, instance.get("candidate_id")),
                    ).fetchall()
                    expected_widget = instance.get("widget") or {}
                    source_states = json.loads(source_row[7] or "[]") if source_row else []
                    on_states = [state.get("value") for state in source_states
                                 if not state.get("is_default")]
                    off_states = [state.get("value") for state in source_states
                                  if state.get("is_default")]
                    if (source_row is None or source_row[0] != instance.get("field_index")
                            or source_row[1] != "boolean" or source_row[2] != instance.get("template_path")
                            or source_row[3] != instance.get("accessible_label")
                            or source_row[4:6] != ("boolean", "checkButton")
                            or (instance.get("printed_identifier") is not None
                                and source_row[6] != instance.get("printed_identifier"))
                            or len(native_widgets) != 1
                            or native_widgets[0][0] != expected_widget.get("field_name")
                            or native_widgets[0][1] != "CheckBox"
                            or instance.get("xfa_on_value") not in on_states
                            or (len(off_states) != 1 and not (
                                candidate.get("value_type_candidate") == "enum" and not off_states
                            ))
                            or on_states[0] != instance.get("xfa_on_value")
                            or (off_states and off_states[0] != instance.get("xfa_off_value"))
                            or (not off_states and instance.get("xfa_off_value") is not None)):
                        raise ValueError("checkbox option no longer matches its pinned PDF evidence")
            verified.append((candidate, digest, evidence))

        with db:
            db.execute(
                "INSERT OR IGNORE INTO intake_semantic_proposal_sets("
                "proposal_set_id,form_id,edition_id,english_sha256,french_sha256,"
                "review_required,semantic_mapping_created,applicable_to_ingest,proposal_json_sha256) "
                "VALUES(?,?,?,?,?,1,0,0,?)",
                (proposal_set_id, draft["form_id"], draft["edition_id"], hashes["en"],
                 hashes["fr"], proposal_set_id),
            )
            for candidate, digest, evidence in verified:
                db.execute(
                    "INSERT OR IGNORE INTO intake_semantic_proposals("
                    "proposal_set_id,field_id_candidate,identifier_kind_candidate,printed_identifier,"
                    "field_key_candidate,occurrence_candidate,value_type_candidate,review_status) "
                    "VALUES(?,?,?,?,?,?,?,?)",
                    (proposal_set_id, candidate["field_id_candidate"],
                     candidate["identifier_kind_candidate"], candidate["printed_identifier"],
                     candidate["field_key_candidate"], candidate["occurrence_candidate"],
                     candidate["value_type_candidate"],
                     "review_required"),
                )
                db.execute(
                    "INSERT OR IGNORE INTO intake_semantic_proposal_localizations("
                    "proposal_set_id,field_id_candidate,language,sha256,candidate_id,"
                    "description_candidate,filling_instruction_candidate,control_states_json,"
                    "source_evidence_json,review_status) VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (proposal_set_id, candidate["field_id_candidate"], candidate["language"],
                     digest, candidate["candidate_id"], candidate["description_candidate"],
                     candidate.get("filling_instruction_candidate"),
                     json.dumps(candidate["control_states_candidate"], ensure_ascii=False,
                                sort_keys=True),
                     json.dumps(evidence, ensure_ascii=False, sort_keys=True), "review_required"),
                )
        proposal_count = db.execute(
            "SELECT COUNT(*) FROM intake_semantic_proposals WHERE proposal_set_id=?",
            (proposal_set_id,),
        ).fetchone()[0]
        localization_count = db.execute(
            "SELECT COUNT(*) FROM intake_semantic_proposal_localizations WHERE proposal_set_id=?",
            (proposal_set_id,),
        ).fetchone()[0]
        expected_proposals = len({c[0]["field_id_candidate"] for c in verified})
        if proposal_count != expected_proposals or localization_count != proposal_count * 2:
            raise ValueError("persisted proposal set has incomplete or conflicting bilingual rows")
    return {
        "proposal_set_id": proposal_set_id,
        "proposal_candidate_count": proposal_count,
        "localized_candidate_count": localization_count,
        "review_required": True,
        "semantic_mapping_created": False,
        "applicable_to_ingest": False,
    }
