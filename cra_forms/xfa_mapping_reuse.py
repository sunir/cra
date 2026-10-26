"""Review-only reuse suggestions from a reviewed bilingual XFA manifest."""

from __future__ import annotations

from typing import Any


_TYPE_COMPATIBILITY = {
    "text": {"text", "date", "year", "identifier", "month_day"},
    "decimal": {"decimal", "integer", "percentage"},
    "percentage": {"decimal", "integer", "percentage"},
    "enum": {"enum", "multi_enum"},
    "boolean": {"boolean"},
}


def suggest_bilingual_xfa_mapping_reuse(
    source_manifest: dict[str, Any], target_proposal: dict[str, Any],
    source_proposal: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Suggest reviewed semantic identities for exact-path fields in the paired language."""
    artifact = target_proposal.get("artifact", {})
    if target_proposal.get("operation") != "draft_xfa_mapping_proposal":
        raise ValueError("target must be an XFA mapping proposal")
    if target_proposal.get("status") != "review_required":
        raise ValueError("target proposal must remain review-required")
    if (source_manifest.get("form_id") != artifact.get("form_id")
            or source_manifest.get("edition") != artifact.get("edition_id")):
        raise ValueError("source manifest and target proposal must describe the same form edition")
    if source_manifest.get("language") == artifact.get("language"):
        raise ValueError("source and target artifacts must use different languages")
    if source_proposal is not None and (
        source_proposal.get("operation") != "draft_xfa_mapping_proposal"
        or source_proposal.get("source_sha256") != source_manifest.get("sha256")
    ):
        raise ValueError("source proposal must match the source manifest artifact")

    source_by_path: dict[str, list[dict[str, Any]]] = {}
    for mapping in source_manifest.get("xfa_field_mappings", []):
        source_by_path.setdefault(mapping["template_path"], []).append(mapping)

    source_candidates = {
        item["template_path"]: item for item in (source_proposal or {}).get("mappings", [])
        if item["template_path"] in source_by_path
    }

    def widget(candidate: dict[str, Any]) -> tuple[int, list[float]] | None:
        bindings = candidate.get("pdf_binding_candidates", [])
        if (not candidate.get("pdf_binding_status", "").startswith("unique_")
                or len(bindings) != 1 or len(bindings[0].get("widgets", [])) != 1):
            return None
        value = bindings[0]["widgets"][0]
        bbox = value.get("bbox")
        if not isinstance(bbox, list) or len(bbox) != 4:
            return None
        return value["page_index"], bbox

    # Geometry is only a fallback when there is a unique nearest same-page
    # source/target pair with matching input type and a single widget on each side.
    geometry_tolerance_points = 10.0
    geometry_edges: dict[str, list[tuple[float, str, dict[str, Any]]]] = {}
    geometry_candidates: dict[str, list[tuple[float, str, dict[str, Any]]]] = {}
    if source_proposal is not None:
        for target in target_proposal.get("mappings", []):
            if source_by_path.get(target["template_path"]):
                continue
            target_widget = widget(target)
            if target_widget is None:
                continue
            matches = []
            for source_path, source in source_candidates.items():
                if len(source_by_path[source_path]) != 1:
                    continue
                source_mapping = source_by_path[source_path][0]
                source_widget = widget(source)
                if (source_widget is None or source.get("input_type") != target.get("input_type")
                        or source_mapping.get("value_type") not in
                        _TYPE_COMPATIBILITY.get(target.get("input_type"), set())
                        or source_widget[0] != target_widget[0]):
                    continue
                distance = max(abs(left - right)
                               for left, right in zip(source_widget[1], target_widget[1]))
                if distance <= geometry_tolerance_points:
                    matches.append((distance, source_path, source_mapping))
            geometry_edges[target["template_path"]] = matches

        # Require mutual unique nearest neighbors. This prevents target order
        # from deciding which field inherits a source mapping when candidates
        # compete for the same widget.
        source_edges: dict[str, list[tuple[float, str]]] = {}
        target_best: dict[str, tuple[float, str, dict[str, Any]]] = {}
        for target_path, matches in geometry_edges.items():
            matches.sort(key=lambda item: (item[0], item[1]))
            if matches and (len(matches) == 1 or matches[0][0] < matches[1][0]):
                target_best[target_path] = matches[0]
            for distance, source_path, _mapping in matches:
                source_edges.setdefault(source_path, []).append((distance, target_path))
        source_best: dict[str, tuple[float, str]] = {}
        for source_path, edges in source_edges.items():
            edges.sort(key=lambda item: (item[0], item[1]))
            if edges and (len(edges) == 1 or edges[0][0] < edges[1][0]):
                source_best[source_path] = edges[0]
        for target_path, (distance, source_path, mapping) in target_best.items():
            if source_best.get(source_path) == (distance, target_path):
                geometry_candidates[target_path] = [(distance, source_path, mapping)]

    suggestions: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []
    for target in target_proposal.get("mappings", []):
        path = target["template_path"]
        source = source_by_path.get(path, [])
        reason = None
        match_method = "exact_template_path"
        source_template_path = path
        geometry_distance = None
        if len(source) != 1:
            geometry_matches = geometry_candidates.get(path, [])
            if not source and len(geometry_matches) == 1:
                geometry_distance, source_path, inherited_mapping = geometry_matches[0]
                source = [inherited_mapping]
                source_template_path = source_path
                match_method = "unique_same_page_widget_geometry"
            else:
                reason = "no_safe_exact_or_geometry_source_mapping" if not source else "multiple_source_mappings"
        if reason is None and source[0].get("input_type") != target.get("input_type"):
            reason = "xfa_input_type_mismatch"
        elif reason is None and source[0].get("value_type") not in _TYPE_COMPATIBILITY.get(target.get("input_type"), set()):
            reason = "source_value_type_incompatible_with_target_input"
        elif reason is None and (
            (source[0].get("binding_mode", "xfa_dataset") == "xfa_dataset"
             and target.get("dataset_match_status") != "unique_name_candidate")
            or (source[0].get("binding_mode") == "acroform_only"
                and target.get("dataset_match_status") not in {"explicit_no_bind", "acroform_only_exact_path"})
        ):
            reason = "target_dataset_binding_not_compatible"
        elif reason is None and (not target.get("pdf_binding_status", "").startswith("unique_")
              or len(target.get("pdf_binding_candidates", [])) != 1
              or len(target["pdf_binding_candidates"][0].get("widgets", [])) != 1):
            reason = "target_pdf_binding_not_unique"
        if reason:
            unresolved.append({"template_path": path, "reason": reason})
            continue

        mapping = source[0]
        suggestion = {
            "template_path": path,
            "source_template_path": source_template_path,
            "suggested_identifier_kind": mapping.get("identifier_kind", "field_key"),
            "suggested_value_type": mapping["value_type"],
            "suggested_binding_mode": mapping.get("binding_mode", "xfa_dataset"),
            "source_accessible_label": mapping.get("accessible_label"),
            "target_accessible_label": target.get("accessible_label"),
            "target_pdf_binding_status": target["pdf_binding_status"],
            "target_pdf_field_name": target["pdf_binding_candidates"][0]["pdf_field_name"],
            "match_method": match_method,
            "review_status": "review_required",
        }
        if geometry_distance is not None:
            suggestion["geometry_max_edge_delta_points"] = geometry_distance
        if suggestion["suggested_identifier_kind"] == "field_key":
            suggestion["suggested_semantic_key"] = mapping["semantic_key"]
            decision_candidate = {
                "template_path": path, "decision": "approve",
                "semantic_key": mapping["semantic_key"], "value_type": mapping["value_type"],
                "binding_mode": mapping.get("binding_mode", "xfa_dataset"),
            }
        else:
            suggestion["suggested_printed_identifier"] = mapping["printed_identifier"]
            suggestion["suggested_occurrence"] = mapping.get("occurrence", 0)
            decision_candidate = {
                "template_path": path, "decision": "approve",
                "identifier_kind": suggestion["suggested_identifier_kind"],
                "printed_identifier": mapping["printed_identifier"],
                "occurrence": mapping.get("occurrence", 0), "value_type": mapping["value_type"],
                "binding_mode": mapping.get("binding_mode", "xfa_dataset"),
            }
        suggestion["review_decision_candidate"] = decision_candidate
        suggestions.append(suggestion)

    return {
        "contract_version": "1",
        "operation": "suggest_bilingual_xfa_mapping_reuse",
        "status": "review_required",
        "source": {"form_id": source_manifest["form_id"], "edition": source_manifest["edition"],
                   "language": source_manifest["language"], "source_sha256": source_manifest["sha256"]},
        "target": {"form_id": artifact["form_id"], "edition": artifact["edition_id"],
                   "language": artifact["language"], "source_sha256": target_proposal["source_sha256"]},
        "counts": {"mapping_suggestions": len(suggestions), "unresolved_candidates": len(unresolved)},
        "suggestions": suggestions,
        "unresolved_candidates": unresolved,
        "semantic_mappings_created": False,
        "capability_promoted": False,
    }
