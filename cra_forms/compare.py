"""Review-oriented diffs between two catalogued editions of one form."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from .catalog import describe_form


def _field_identity(field: dict[str, Any]) -> tuple[str, str, int]:
    return field["identifier_kind"], field["printed_identifier"], field["occurrence"]


def _field_map(contract: dict[str, Any]) -> dict[tuple[str, str, int], list[dict[str, Any]]]:
    indexed: dict[tuple[str, str, int], list[dict[str, Any]]] = defaultdict(list)
    for field in contract["semantic_fields"]:
        indexed[_field_identity(field)].append(field)
    for matches in indexed.values():
        matches.sort(key=lambda item: (item["value_type"], item["field_id"]))
    return indexed


def _field_pairs(
    before: list[dict[str, Any]], after: list[dict[str, Any]],
) -> tuple[list[tuple[dict[str, Any], dict[str, Any]]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Pair repeated printed identifiers by stable PDF/XFA binding evidence first."""
    old_remaining, new_remaining = list(before), list(after)
    pairs: list[tuple[dict[str, Any], dict[str, Any]]] = []

    def bindings(field: dict[str, Any]) -> tuple[Any, ...] | None:
        identity = tuple(field.get(key) for key in (
            "source_template_path", "dataset_path_candidate", "pdf_field_name_candidate",
        ))
        return identity if any(value is not None for value in identity) else None

    old_by_binding: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
    new_by_binding: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
    for field in old_remaining:
        if (identity := bindings(field)) is not None:
            old_by_binding[identity].append(field)
    for field in new_remaining:
        if (identity := bindings(field)) is not None:
            new_by_binding[identity].append(field)
    matched: set[tuple[Any, ...]] = set()
    for identity in sorted(old_by_binding.keys() & new_by_binding.keys(), key=repr):
        if len(old_by_binding[identity]) == len(new_by_binding[identity]) == 1:
            pairs.append((old_by_binding[identity][0], new_by_binding[identity][0]))
            matched.add(identity)
    for identity in sorted(matched, key=repr):
        old_remaining.remove(old_by_binding[identity][0])
        new_remaining.remove(new_by_binding[identity][0])

    old_remaining.sort(key=lambda item: (item["value_type"], item["field_id"]))
    new_remaining.sort(key=lambda item: (item["value_type"], item["field_id"]))
    shared = min(len(old_remaining), len(new_remaining))
    pairs.extend(zip(old_remaining[:shared], new_remaining[:shared], strict=True))
    return pairs, old_remaining[shared:], new_remaining[shared:]


def _layout(contract: dict[str, Any]) -> list[dict[str, Any]]:
    return [{
        "page_index": page["page_index"], "width": page["width"], "height": page["height"],
        "rotation": page["rotation"], "media_box": [page["media_x0"], page["media_y0"], page["media_x1"], page["media_y1"]],
        "crop_box": [page["crop_x0"], page["crop_y0"], page["crop_x1"], page["crop_y1"]],
    } for artifact in contract["artifacts"] for page in artifact["pages"]]


def _edition_context(contract: dict[str, Any]) -> list[dict[str, Any]]:
    rows = sorted({
        (artifact["edition_id"], artifact["applicability"], artifact["published_date"])
        for artifact in contract["artifacts"]
    })
    return [{"edition_id": edition_id, "applicability": applicability,
             "published_date": published_date}
            for edition_id, applicability, published_date in rows]


def _artifact_sources(contract: dict[str, Any]) -> list[dict[str, Any]]:
    return sorted(({
        "language": artifact["language"], "sha256": artifact["sha256"],
        "source_url": artifact["source_url"], "media_type": artifact["media_type"],
        "resource_kind": artifact["resource_kind"], "has_xfa": artifact["has_xfa"],
        "counts": artifact["counts"], "read_status": artifact["read_status"],
        "fill_status": artifact["fill_status"],
    } for artifact in contract["artifacts"]), key=lambda item: (item["language"], item["sha256"]))


def _rule_identity(rule: dict[str, Any]) -> tuple[Any, ...]:
    targets = tuple(sorted(
        (target.get("target_form_id_candidate"), target.get("relationship"))
        for target in rule.get("targets", [])
    ))
    field_targets = tuple(sorted(
        (target.get("identifier_kind"), target.get("printed_identifier"), target.get("target_template_path"))
        for target in rule.get("field_targets", [])
    ))
    return (
        rule.get("rule_kind"), rule.get("source_page_index"), rule.get("source_template_path"),
        targets, field_targets,
    )


def _rule_map(contract: dict[str, Any]) -> dict[tuple[Any, ...], list[dict[str, Any]]]:
    indexed: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
    for rule in contract["rules"]:
        indexed[_rule_identity(rule)].append(rule)
    for matches in indexed.values():
        matches.sort(key=lambda item: (item.get("rule_text") or "", item.get("rule_id") or ""))
    return indexed


def _field_changes(before: dict[str, Any], after: dict[str, Any]) -> list[dict[str, Any]]:
    attributes = (
        "value_type", "normalization_status", "description", "filling_instructions",
        "localization_status", "source_template_path", "dataset_path_candidate",
        "dataset_match_status", "pdf_field_name_candidate", "pdf_match_status", "binding_status",
        "widgets", "options",
    )
    return [{"attribute": name, "before": before.get(name), "after": after.get(name)}
            for name in attributes if before.get(name) != after.get(name)]


def _rule_changes(before: dict[str, Any], after: dict[str, Any]) -> list[dict[str, Any]]:
    attributes = ("rule_text", "condition_text", "logic_status", "localization_status", "targets", "field_targets")
    changes = []
    for name in attributes:
        old_value, new_value = before.get(name), after.get(name)
        if name == "field_targets":
            # Semantic field IDs are edition-scoped; compare the stable printed target and path.
            stable = lambda values: sorted((
                item.get("identifier_kind"), item.get("printed_identifier"),
                item.get("target_template_path"), item.get("relationship"),
                item.get("normalization_status"),
            ) for item in values or [])
            if stable(old_value) == stable(new_value):
                continue
        elif old_value == new_value:
            continue
        changes.append({"attribute": name, "before": old_value, "after": new_value})
    return changes


def compare_editions(
    database_path: str,
    form_id: str,
    from_edition: str,
    to_edition: str,
    language: str,
) -> dict[str, Any]:
    """Report semantic, rule, and page-layout changes without approving mappings."""
    if from_edition == to_edition:
        raise ValueError("edition diff requires two different edition IDs")
    before = describe_form(database_path, form_id, language, from_edition)
    after = describe_form(database_path, form_id, language, to_edition)
    old_fields, new_fields = _field_map(before), _field_map(after)
    field_changes: list[dict[str, Any]] = []
    added_fields: list[dict[str, Any]] = []
    removed_fields: list[dict[str, Any]] = []
    changed_identity: list[dict[str, Any]] = []
    for identity in sorted(old_fields.keys() | new_fields.keys()):
        old = old_fields.get(identity, [])
        new = new_fields.get(identity, [])
        pairs, removed, added = _field_pairs(old, new)
        for old_field, new_field in pairs:
            changes = _field_changes(old_field, new_field)
            if changes:
                field_changes.append({
                    "identifier": {"kind": identity[0], "printed": identity[1], "occurrence": identity[2]},
                    "before_field_id": old_field["field_id"], "after_field_id": new_field["field_id"],
                    "changes": changes,
                })
        for field in removed:
            removed_fields.append({"field_id": field["field_id"], "identifier": {
                "kind": identity[0], "printed": identity[1], "occurrence": identity[2],
                "value_type": field["value_type"],
            }})
        for field in added:
            added_fields.append({"field_id": field["field_id"], "identifier": {
                "kind": identity[0], "printed": identity[1], "occurrence": identity[2],
                "value_type": field["value_type"],
            }})
        if len(old) != len(new) and old and new:
            changed_identity.append({"kind": identity[0], "printed": identity[1], "occurrence": identity[2],
                                    "before_count": len(old), "after_count": len(new)})

    old_rules, new_rules = _rule_map(before), _rule_map(after)
    rule_changes: list[dict[str, Any]] = []
    added_rules: list[dict[str, Any]] = []
    removed_rules: list[dict[str, Any]] = []
    for identity in sorted(old_rules.keys() | new_rules.keys(), key=repr):
        old, new = old_rules.get(identity, []), new_rules.get(identity, [])
        shared = min(len(old), len(new))
        for index in range(shared):
            changes = _rule_changes(old[index], new[index])
            if changes:
                rule_changes.append({"rule_kind": old[index].get("rule_kind"),
                                     "before_rule_id": old[index].get("rule_id"),
                                     "after_rule_id": new[index].get("rule_id"), "changes": changes})
        removed_rules.extend({"rule_id": rule.get("rule_id"), "rule_kind": rule.get("rule_kind")} for rule in old[shared:])
        added_rules.extend({"rule_id": rule.get("rule_id"), "rule_kind": rule.get("rule_kind")} for rule in new[shared:])

    before_hashes = sorted(item["sha256"] for item in before["artifacts"])
    after_hashes = sorted(item["sha256"] for item in after["artifacts"])
    before_context, after_context = _edition_context(before), _edition_context(after)
    before_sources, after_sources = _artifact_sources(before), _artifact_sources(after)
    source_locations_changed = sorted(
        (item["language"], item["source_url"]) for item in before_sources
    ) != sorted((item["language"], item["source_url"]) for item in after_sources)
    artifact_structure_changed = sorted(
        (item["language"], item["media_type"], item["resource_kind"], item["has_xfa"],
         item["counts"]["pages"], item["counts"]["pdf_fields"], item["counts"]["widgets"])
        for item in before_sources
    ) != sorted(
        (item["language"], item["media_type"], item["resource_kind"], item["has_xfa"],
         item["counts"]["pages"], item["counts"]["pdf_fields"], item["counts"]["widgets"])
        for item in after_sources
    )
    capability_changed = sorted(
        (item["language"], item["read_status"], item["fill_status"]) for item in before_sources
    ) != sorted(
        (item["language"], item["read_status"], item["fill_status"]) for item in after_sources
    )
    layout_before, layout_after = _layout(before), _layout(after)
    page_layout_changed = layout_before != layout_after
    field_geometry_changed = any(
        change["attribute"] == "widgets"
        for field_change in field_changes for change in field_change["changes"]
    )
    binding_attributes = {
        "source_template_path", "dataset_path_candidate", "dataset_match_status",
        "pdf_field_name_candidate", "pdf_match_status", "binding_status",
    }
    binding_changed = any(
        change["attribute"] in binding_attributes
        for field_change in field_changes for change in field_change["changes"]
    )
    source_changed = before_hashes != after_hashes
    impact = ["source_artifact_review"] if source_changed else []
    if source_locations_changed:
        impact.append("source_provenance_review")
    if before_context != after_context:
        impact.append("edition_context_review")
    if artifact_structure_changed:
        impact.append("artifact_structure_review")
    if capability_changed:
        impact.append("capability_review")
    if added_fields or removed_fields or field_changes:
        impact.append("semantic_field_review")
    if added_rules or removed_rules or rule_changes:
        impact.append("rule_review")
    if binding_changed:
        impact.append("binding_review")
    if page_layout_changed or field_geometry_changed:
        impact.append("layout_and_binding_review")
    return {
        "contract_version": "2", "operation": "diff_editions", "status": "review_required",
        "form_id": form_id, "language": language,
        "from_edition": {"edition_id": from_edition, "artifact_sha256": before_hashes},
        "to_edition": {"edition_id": to_edition, "artifact_sha256": after_hashes},
        "source_changed": source_changed,
        "edition_context": {"before": before_context, "after": after_context,
                            "changed": before_context != after_context},
        "artifact_sources": {"before": before_sources, "after": after_sources,
                              "source_locations_changed": source_locations_changed,
                              "structure_changed": artifact_structure_changed,
                              "capability_changed": capability_changed},
        "fields": {"added": added_fields, "removed": removed_fields,
                   "changed": field_changes, "identity_cardinality_changed": changed_identity},
        "rules": {"added": added_rules, "removed": removed_rules, "changed": rule_changes},
        "layout": {"before": layout_before, "after": layout_after,
                   "page_layout_changed": page_layout_changed,
                   "field_geometry_changed": field_geometry_changed,
                   "changed": page_layout_changed or field_geometry_changed},
        "mapping_impact": impact,
        "promotion_status": "not_evaluated",
    }
