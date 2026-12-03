"""Turn explicit review decisions into manifest-ready XFA mapping declarations."""

from __future__ import annotations

import re
import unicodedata
from typing import Any


_VALUE_TYPES = {
    "boolean", "date", "decimal", "enum", "identifier", "integer",
    "month_day", "multi_enum", "percentage", "text", "year",
}
_IDENTIFIER_KINDS = {"field_key", "line", "box", "amount", "amount_code"}
_TYPE_COMPATIBILITY = {
    "text": {"text", "date", "year", "identifier", "month_day"},
    # XFA identifier controls can hold normalized identifiers such as SINs;
    # the PDF's text widget is a transport detail, not a semantic text type.
    "identifier": {"identifier", "text"},
    "date": {"date"},
    "decimal": {"decimal", "integer", "percentage"},
    "percentage": {"decimal", "integer", "percentage"},
    "enum": {"enum", "multi_enum"},
    "boolean": {"boolean"},
}


def _canonical_xfa_path(name: str) -> str:
    return ".".join(part.split("[")[0] for part in name.split("."))


def _valid_semantic_key(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    return bool(re.fullmatch(r"[a-z][a-z0-9_]*", normalized))


def review_xfa_mapping_proposal(
    proposal: dict[str, Any], reviewer: str, decisions: list[dict[str, Any]],
) -> dict[str, Any]:
    """Validate complete review decisions and produce a non-applied manifest fragment."""
    if (proposal.get("operation") != "draft_xfa_mapping_proposal"
            or proposal.get("status") != "review_required"
            or proposal.get("semantic_mappings_created") is not False):
        raise ValueError("input is not a review-required XFA mapping proposal")
    if not isinstance(reviewer, str) or not reviewer.strip():
        raise ValueError("reviewer must be non-empty text")
    if not isinstance(decisions, list):
        raise ValueError("decisions must be a list")
    candidates = {item["template_path"]: item for item in proposal.get("mappings", [])}
    if not candidates:
        raise ValueError("proposal has no field candidates")
    decisions_by_path: dict[str, dict[str, Any]] = {}
    for decision in decisions:
        if not isinstance(decision, dict):
            raise ValueError("each review decision must be an object")
        path = decision.get("template_path")
        if not isinstance(path, str) or path not in candidates:
            raise ValueError("review decision refers to a path outside the proposal")
        if path in decisions_by_path:
            raise ValueError("review decisions must contain each proposal path once")
        if decision.get("decision") not in {"approve", "exclude"}:
            raise ValueError("decision must be approve or exclude")
        decisions_by_path[path] = decision
    if set(decisions_by_path) != set(candidates):
        raise ValueError("review decisions must explicitly cover every proposal candidate")

    mappings = []
    excluded = []
    for path, candidate in candidates.items():
        decision = decisions_by_path[path]
        if decision["decision"] == "exclude":
            rationale = decision.get("rationale")
            if not isinstance(rationale, str) or not rationale.strip():
                raise ValueError("excluded candidates require a review rationale")
            excluded.append({"template_path": path, "rationale": rationale})
            continue

        binding_mode = decision.get("binding_mode", "xfa_dataset")
        if binding_mode not in {"xfa_dataset", "acroform_only"}:
            raise ValueError("binding_mode must be xfa_dataset or acroform_only")
        requested_pdf_name = decision.get("pdf_field_name")
        binding_candidates = candidate.get("pdf_binding_candidates", [])
        widget_count = (
            2 if candidate.get("control_type") == "exclusiveGroup"
            and candidate.get("input_type") == "boolean" else 1
        )
        if requested_pdf_name is None:
            if (not candidate.get("pdf_binding_status", "").startswith("unique_")
                    or len(binding_candidates) != 1
                    or len(binding_candidates[0].get("widgets", [])) != widget_count):
                raise ValueError(
                    "approved candidates require one unique PDF binding and the verified widget count"
                )
            selected_pdf = binding_candidates[0]
        else:
            if binding_mode != "acroform_only" or not isinstance(requested_pdf_name, str):
                raise ValueError("an exact PDF field selection requires an AcroForm-only binding")
            selected = [item for item in binding_candidates
                        if item.get("pdf_field_name") == requested_pdf_name
                        and len(item.get("widgets", [])) == widget_count]
            if len(selected) != 1:
                raise ValueError("exact PDF field selection must identify one candidate and the verified widget count")
            selected_pdf = selected[0]
        if candidate.get("access") in {"protected", "readOnly"}:
            raise ValueError("approved candidates cannot be protected or read-only")
        if (binding_mode == "xfa_dataset"
                and candidate.get("dataset_match_status") != "unique_name_candidate"):
            raise ValueError("XFA dataset bindings require a unique writable dataset path")
        if (binding_mode == "acroform_only"
                and candidate.get("dataset_match_status") not in {"explicit_no_bind", "acroform_only_exact_path"}
                and not (requested_pdf_name is not None
                         and candidate.get("dataset_match_status") in {
                             "ambiguous_template_instances", "ambiguous_name_candidates",
                             "unique_name_candidate",
                         })):
            raise ValueError("AcroForm-only bindings require no dataset path or an exact native field selection for an ambiguous or runtime-unavailable XFA path")

        identifier_kind = decision.get("identifier_kind", "field_key")
        if identifier_kind not in _IDENTIFIER_KINDS:
            raise ValueError("identifier_kind must be field_key, line, box, amount, or amount_code")
        value_type = decision.get("value_type")
        if value_type not in _VALUE_TYPES:
            raise ValueError("approved candidate requires a supported reviewed value_type")
        compatible_types = set(_TYPE_COMPATIBILITY.get(candidate.get("input_type"), set()))
        label = (candidate.get("accessible_label") or "").casefold()
        # A few CRA XFA templates misdeclare the signer role as a date. Keep
        # the observed input type in the pinned evidence, while allowing the
        # accessible role label to establish text semantics explicitly.
        if (candidate.get("input_type") == "date"
                and any(term in label for term in
                        ("position or office", "titre ou poste"))):
            compatible_types.add("text")
        if value_type not in compatible_types:
            raise ValueError("reviewed value_type is incompatible with the observed XFA input type")

        mapping = {
            "template_path": path,
            "value_type": value_type,
            "input_type": candidate["input_type"],
            "control_type": candidate["control_type"],
            "format_picture": candidate.get("format_picture"),
            "accessible_label": candidate.get("accessible_label"),
            "pdf_template_path": _canonical_xfa_path(selected_pdf["pdf_field_name"]),
            "pdf_field_type": selected_pdf["pdf_field_type"],
            "identifier_kind": identifier_kind,
            "binding_mode": binding_mode,
        }
        if requested_pdf_name is not None:
            mapping["pdf_field_name"] = requested_pdf_name
        dataset_path = candidate.get("dataset_path_candidate")
        if binding_mode == "xfa_dataset" and dataset_path and dataset_path != path:
            bind_match = candidate.get("bind_match")
            if not isinstance(bind_match, str) or not bind_match:
                raise ValueError("non-template XFA dataset paths require explicit bind-match evidence")
            mapping["dataset_path"] = dataset_path
            mapping["bind_match"] = bind_match
        if identifier_kind == "field_key":
            semantic_key = decision.get("semantic_key")
            if not _valid_semantic_key(semantic_key):
                raise ValueError("field_key mappings require a lowercase snake_case semantic_key")
            mapping["semantic_key"] = semantic_key
        else:
            printed_identifier = decision.get("printed_identifier")
            occurrence = decision.get("occurrence", 0)
            if not isinstance(printed_identifier, str) or not printed_identifier.strip():
                raise ValueError("printed-identifier mappings require a printed_identifier")
            if not isinstance(occurrence, int) or occurrence < 0:
                raise ValueError("occurrence must be a non-negative integer")
            mapping["printed_identifier"] = printed_identifier
            mapping["occurrence"] = occurrence
        mappings.append(mapping)

        # One XFA instance can back multiple independent native PDF fields.
        # Keep the source XFA evidence shared, but require an exact native
        # field selection and a distinct semantic occurrence for each extra
        # output/input box.
        additional_instances = decision.get("additional_instances", [])
        if not isinstance(additional_instances, list):
            raise ValueError("additional_instances must be a list")
        if additional_instances and (
            binding_mode != "acroform_only" or requested_pdf_name is None
            or identifier_kind == "field_key"
        ):
            raise ValueError(
                "additional native instances require a numbered AcroForm-only mapping"
            )
        used_pdf_names = {requested_pdf_name} if requested_pdf_name is not None else set()
        for instance in additional_instances:
            if not isinstance(instance, dict):
                raise ValueError("each additional native instance must be an object")
            pdf_name = instance.get("pdf_field_name")
            instance_occurrence = instance.get("occurrence")
            description = instance.get("description")
            if (not isinstance(pdf_name, str) or not pdf_name.strip()
                    or not isinstance(instance_occurrence, int)
                    or isinstance(instance_occurrence, bool) or instance_occurrence < 0
                    or not isinstance(description, str) or not description.strip()):
                raise ValueError(
                    "additional native instances require an exact PDF field, occurrence, and description"
                )
            if pdf_name in used_pdf_names:
                raise ValueError("each native instance must select a distinct PDF field")
            selected = [item for item in binding_candidates
                        if item.get("pdf_field_name") == pdf_name
                        and len(item.get("widgets", [])) == widget_count]
            if len(selected) != 1:
                raise ValueError(
                    "additional native instance must identify one exact field with the verified widget count"
                )
            if instance_occurrence == mapping.get("occurrence", 0):
                raise ValueError("additional native instances require distinct occurrences")
            used_pdf_names.add(pdf_name)
            extra_mapping = dict(mapping)
            extra_mapping["pdf_field_name"] = pdf_name
            extra_mapping["pdf_template_path"] = _canonical_xfa_path(pdf_name)
            extra_mapping["occurrence"] = instance_occurrence
            extra_mapping["description"] = description.strip()
            mappings.append(extra_mapping)

    semantic_keys = [item.get("semantic_key") for item in mappings if item.get("semantic_key")]
    if len(semantic_keys) != len(set(semantic_keys)):
        raise ValueError("approved field_key semantic keys must be unique")
    identity_keys = [
        (item["identifier_kind"], item.get("printed_identifier"), item.get("occurrence"), item["value_type"])
        for item in mappings if item["identifier_kind"] != "field_key"
    ]
    if len(identity_keys) != len(set(identity_keys)):
        raise ValueError("approved line/box identifiers and occurrences must be unique")

    artifact = proposal["artifact"]
    return {
        "contract_version": "1",
        "operation": "review_xfa_mapping_proposal",
        "status": "reviewed_manifest_fragment",
        "reviewer": reviewer.strip(),
        "source_sha256": proposal["source_sha256"],
        "form_id": artifact["form_id"],
        "edition": artifact["edition_id"],
        "language": artifact["language"],
        "approved_mapping_count": len(mappings),
        "excluded_candidate_count": len(excluded),
        "xfa_field_mappings": mappings,
        "excluded_candidates": excluded,
        "applied_to_catalog": False,
        "capability_promoted": False,
    }


def merge_reviewed_xfa_fragment(manifest: dict[str, Any], fragment: dict[str, Any]) -> dict[str, Any]:
    """Merge an artifact-pinned reviewed fragment into its source manifest."""
    if fragment.get("operation") != "review_xfa_mapping_proposal" or fragment.get("status") != "reviewed_manifest_fragment":
        raise ValueError("input is not a reviewed XFA manifest fragment")
    if fragment.get("applied_to_catalog") is not False or fragment.get("capability_promoted") is not False:
        raise ValueError("review fragment cannot claim catalog application or capability promotion")
    identity = {
        "source_sha256": manifest.get("sha256"),
        "form_id": manifest.get("form_id"),
        "edition": manifest.get("edition"),
        "language": manifest.get("language"),
    }
    fragment_identity = {key: fragment.get(key) for key in identity}
    if identity != fragment_identity:
        raise ValueError("review fragment artifact identity does not match the manifest")

    existing = manifest.get("xfa_field_mappings", [])
    approved = fragment.get("xfa_field_mappings")
    existing_options = manifest.get("xfa_option_mappings", [])
    approved_options = fragment.get("xfa_option_mappings", [])
    existing_checkbox_groups = manifest.get("xfa_repeated_checkbox_group_mappings", [])
    approved_checkbox_groups = fragment.get("xfa_repeated_checkbox_group_mappings", [])
    if (not isinstance(existing, list) or not isinstance(approved, list)
            or not isinstance(existing_options, list) or not isinstance(approved_options, list)
            or not isinstance(existing_checkbox_groups, list)
            or not isinstance(approved_checkbox_groups, list)):
        raise ValueError("manifest and review fragment XFA mappings must be lists")
    approved_paths = {
        item.get("template_path") for item in approved if isinstance(item, dict)
    }
    merged_mappings = [
        item for item in existing
        if isinstance(item, dict) and item.get("template_path") not in approved_paths
    ]
    for item in approved:
        if not isinstance(item, dict) or not isinstance(item.get("template_path"), str):
            raise ValueError("reviewed XFA mappings must identify a template_path")
        merged_mappings.append(item)
    options_by_path = {
        item.get("template_path"): item for item in existing_options if isinstance(item, dict)
    }
    for item in approved_options:
        if not isinstance(item, dict) or not isinstance(item.get("template_path"), str):
            raise ValueError("reviewed XFA option mappings must identify a template_path")
        options_by_path[item["template_path"]] = item
    checkbox_groups_by_path = {
        item.get("template_path"): item for item in existing_checkbox_groups
        if isinstance(item, dict)
    }
    for item in approved_checkbox_groups:
        if not isinstance(item, dict) or not isinstance(item.get("template_path"), str):
            raise ValueError("reviewed checkbox groups must identify a template_path")
        checkbox_groups_by_path[item["template_path"]] = item
    merged = {**manifest, "xfa_field_mappings": merged_mappings}
    if "xfa_option_mappings" in manifest or approved_options:
        merged["xfa_option_mappings"] = list(options_by_path.values())
    if "xfa_repeated_checkbox_group_mappings" in manifest or approved_checkbox_groups:
        merged["xfa_repeated_checkbox_group_mappings"] = list(checkbox_groups_by_path.values())
    review_evidence = {
        "reviewer": fragment["reviewer"],
        "source_sha256": fragment["source_sha256"],
        "approved_mapping_count": fragment["approved_mapping_count"],
        "excluded_candidate_count": fragment["excluded_candidate_count"],
        "status": "reviewed",
    }
    if "approved_option_mapping_count" in fragment:
        review_evidence["approved_option_mapping_count"] = fragment["approved_option_mapping_count"]
    if "approved_repeated_checkbox_group_count" in fragment:
        review_evidence["approved_repeated_checkbox_group_count"] = fragment[
            "approved_repeated_checkbox_group_count"
        ]
    merged["mapping_review_evidence"] = review_evidence
    return merged
