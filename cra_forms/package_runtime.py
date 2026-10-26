"""Fill a selected return from a package request and emit a package-level report."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
from functools import lru_cache
from importlib.resources import files
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from .catalog import describe_form
from .package import describe_package
from .runtime import fill_form, read_form
from .static_runtime import read_static_form


def _install_staged_outputs(staged: list[tuple[Path, Path, dict[str, Any], str]]) -> None:
    """Install a package's staged PDFs, restoring existing destinations on failure."""
    backups: dict[Path, Path | None] = {}
    installed: set[Path] = set()
    preserve_backups = False
    try:
        for _stage_path, destination, _document, _digest in staged:
            if destination.exists():
                with tempfile.NamedTemporaryFile(
                    dir=destination.parent,
                    prefix=f".{destination.name}.",
                    suffix=".backup",
                    delete=False,
                ) as backup_file:
                    backup_path = Path(backup_file.name)
                backups[destination] = backup_path
                shutil.copy2(destination, backup_path)
            else:
                backups[destination] = None

        for stage_path, destination, _document, _digest in staged:
            os.replace(stage_path, destination)
            installed.add(destination)
    except BaseException as install_error:
        rollback_errors = []
        for _stage_path, destination, _document, _digest in reversed(staged):
            backup_path = backups.get(destination)
            try:
                if destination in installed:
                    if backup_path is None:
                        destination.unlink(missing_ok=True)
                    else:
                        os.replace(backup_path, destination)
                        backups[destination] = None
                elif backup_path is not None:
                    backup_path.unlink(missing_ok=True)
                    backups[destination] = None
            except OSError as rollback_error:
                rollback_errors.append((destination, backup_path, rollback_error))
        if rollback_errors:
            preserve_backups = True
            details = "; ".join(
                f"{destination}: backup {backup_path} retained ({error})"
                for destination, backup_path, error in rollback_errors
            )
            raise RuntimeError(f"package output install failed and rollback was incomplete: {details}") from install_error
        raise
    finally:
        for backup_path in backups.values():
            if backup_path is not None and not preserve_backups:
                backup_path.unlink(missing_ok=True)


@lru_cache(maxsize=1)
def _package_request_validator() -> Draft202012Validator:
    schema_path = files("cra_forms").joinpath("schemas/package-fill-request.schema.json")
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def fill_package(database_path: Path | str, request: dict[str, Any]) -> dict[str, Any]:
    """Fill the selected return, verify each value by readback, and retain open dependencies."""
    if not isinstance(request, dict):
        raise ValueError("package request must be a JSON object")
    required = {"form_id", "edition_id", "language", "template", "output"}
    missing = required - request.keys()
    if missing:
        raise ValueError(f"package request is missing: {', '.join(sorted(missing))}")
    extra = request.keys() - required - {
        "context", "artifact_sha256", "values", "supporting_documents", "transfers",
        "schedule_outputs", "document_outputs", "discovery_crawl",
    }
    if extra:
        raise ValueError(f"package request has unsupported keys: {', '.join(sorted(extra))}")
    error = next(_package_request_validator().iter_errors(request), None)
    if error is not None:
        location = ".".join(str(part) for part in error.absolute_path) or "$"
        raise ValueError(f"package request does not match schema at {location}: {error.message}") from error
    values = request.get("values", {})
    if not isinstance(values, dict) or any(
        not isinstance(key, str) or not isinstance(value, (str, bool)) for key, value in values.items()
    ):
        raise ValueError("package request values must be a JSON object of strings or booleans")
    context = request.get("context", {})
    if not isinstance(context, dict):
        raise ValueError("package request context must be a JSON object")
    inventory = describe_package(
        database_path, request["form_id"], request["edition_id"], request["language"], context,
        request.get("discovery_crawl"),
    )
    supporting_documents = request.get("supporting_documents", [])
    transfers = request.get("transfers", [])
    schedule_outputs = request.get("schedule_outputs", [])
    document_outputs = request.get("document_outputs", [])
    if (not isinstance(supporting_documents, list) or not isinstance(transfers, list)
            or not isinstance(schedule_outputs, list) or not isinstance(document_outputs, list)):
        raise ValueError("supporting_documents, transfers, schedule_outputs, and document_outputs must be arrays")
    supporting_source_paths = {
        Path(source["template"]).resolve()
        for source in supporting_documents
        if isinstance(source, dict) and isinstance(source.get("template"), str)
    }
    dependencies = {
        item["target_form_id_candidate"]: item for item in inventory["dependencies"]
        if item["target_identifier_kind"] == "document"
    }
    dependencies.update({
        item["target_form_id_candidate"]: item for item in inventory["discovered_package_forms"]
        if item.get("catalogued_role") == "schedule"
    })
    validated_schedules = []
    validated_documents = []
    requested_paths = {Path(request["output"]).resolve()}
    if requested_paths == {Path(request["template"]).resolve()}:
        raise ValueError("output PDF must not overwrite its source template")
    for schedule in schedule_outputs:
        required_schedule = {"form_id", "edition_id", "language", "template", "output", "values"}
        if not isinstance(schedule, dict) or not required_schedule <= schedule.keys() or schedule.keys() - required_schedule - {"artifact_sha256"}:
            raise ValueError("each schedule output must name form_id, edition_id, language, template, output, and values")
        if not all(isinstance(schedule[key], str) and schedule[key] for key in ("form_id", "edition_id", "language", "template", "output")):
            raise ValueError("schedule output identifiers and paths must be non-empty strings")
        if schedule["language"] != request["language"]:
            raise ValueError("schedule output language must match the selected return")
        schedule_values = schedule["values"]
        if not isinstance(schedule_values, dict) or not schedule_values or any(
            not isinstance(key, str) or not isinstance(value, (str, bool)) for key, value in schedule_values.items()
        ):
            raise ValueError("schedule output values must be a non-empty JSON object of strings or booleans")
        dependency = dependencies.get(schedule["form_id"])
        if dependency is None or dependency["catalog_status"] != "catalogued":
            raise ValueError(f"schedule {schedule['form_id']!r} is not a catalogued dependency of this return")
        matching_artifact = next((
            artifact for artifact in dependency.get("matching_target_artifacts", [])
            if artifact.get("edition_id") == schedule["edition_id"]
        ), None)
        if matching_artifact is None:
            raise ValueError(f"schedule edition {schedule['edition_id']!r} is not a sourced artifact of this return package")
        if schedule.get("artifact_sha256") and schedule["artifact_sha256"] != matching_artifact.get("sha256"):
            raise ValueError("schedule artifact hash does not match the sourced package artifact")
        with sqlite3.connect(database_path) as db:
            role = db.execute(
                "SELECT f.role FROM forms f JOIN editions e ON e.form_id=f.form_id "
                "WHERE f.form_id=? AND e.edition_id=?", (schedule["form_id"], schedule["edition_id"])
            ).fetchone()
        if role is None or role[0] != "schedule":
            raise ValueError(f"document {schedule['form_id']!r} is not a catalogued schedule")
        path = Path(schedule["output"]).resolve()
        if path == Path(schedule["template"]).resolve():
            raise ValueError("schedule output PDF must not overwrite its source template")
        if path in requested_paths:
            raise ValueError("generated document output paths must be unique")
        requested_paths.add(path)
        validated_schedules.append(schedule)
    for document in document_outputs:
        required_document = {"document_id", "form_id", "edition_id", "language", "template", "output", "values"}
        if (not isinstance(document, dict) or not required_document <= document.keys()
                or document.keys() - required_document - {"artifact_sha256"}):
            raise ValueError("each document output must name document_id, form_id, edition_id, language, template, output, and values")
        if not all(isinstance(document[key], str) and document[key]
                   for key in ("document_id", "form_id", "edition_id", "language", "template", "output")):
            raise ValueError("document output identifiers and paths must be non-empty strings")
        if document["document_id"] == "primary-return":
            raise ValueError("generated document IDs must not use the reserved primary-return ID")
        if document["language"] != request["language"]:
            raise ValueError("document output language must match the selected return")
        document_values = document["values"]
        if not isinstance(document_values, dict) or not document_values or any(
            not isinstance(key, str) or not isinstance(value, (str, bool))
            for key, value in document_values.items()
        ):
            raise ValueError("document output values must be a non-empty JSON object of strings or booleans")
        with sqlite3.connect(database_path) as db:
            artifact = db.execute(
                "SELECT a.sha256, f.role FROM artifacts a JOIN editions e USING(edition_id) "
                "JOIN forms f ON f.form_id=e.form_id WHERE e.form_id=? AND e.edition_id=? AND a.language=?",
                (document["form_id"], document["edition_id"], document["language"]),
            ).fetchone()
        if artifact is None or artifact[1] not in {"schedule", "worksheet"}:
            raise ValueError(f"document {document['form_id']!r} is not a catalogued schedule or worksheet")
        if document.get("artifact_sha256") and document["artifact_sha256"] != artifact[0]:
            raise ValueError("document output artifact hash does not match its catalogued edition")
        path = Path(document["output"]).resolve()
        if path == Path(document["template"]).resolve():
            raise ValueError("document output PDF must not overwrite its source template")
        if path in requested_paths:
            raise ValueError("generated document output paths must be unique")
        requested_paths.add(path)
        validated_documents.append({**document, "artifact_sha256": artifact[0], "role": artifact[1]})
    source_paths = {Path(request["template"]).resolve()} | {
        Path(schedule["template"]).resolve() for schedule in validated_schedules
    } | {
        Path(document["template"]).resolve() for document in validated_documents
    } | supporting_source_paths
    if requested_paths & source_paths:
        raise ValueError("generated document output paths must not overwrite source templates")
    read_sources: dict[str, dict[str, Any]] = {}
    source_reports = []
    for source in supporting_documents:
        if not isinstance(source, dict):
            raise ValueError("each supporting document must be an object")
        source_required = {"document_id", "form_id", "edition_id", "language", "template", "field_ids"}
        if not source_required <= source.keys() or source.keys() - source_required - {"artifact_sha256"}:
            raise ValueError("supporting document has missing or unsupported keys")
        document_id = source["document_id"]
        if not isinstance(document_id, str) or not document_id or document_id == "primary-return" or document_id in read_sources:
            raise ValueError("supporting document IDs must be unique non-empty strings")
        field_ids = source["field_ids"]
        if not isinstance(field_ids, list) or not field_ids or any(not isinstance(field_id, str) for field_id in field_ids):
            raise ValueError("supporting document field_ids must be a non-empty string array")
        with sqlite3.connect(database_path) as db:
            role = db.execute(
                "SELECT f.role FROM forms f JOIN editions e ON e.form_id=f.form_id "
                "WHERE f.form_id=? AND e.edition_id=?",
                (source["form_id"], source["edition_id"]),
            ).fetchone()
            source_artifact = db.execute(
                "SELECT a.sha256, a.resource_kind FROM artifacts a JOIN editions e USING(edition_id) "
                "WHERE e.form_id=? AND e.edition_id=? AND a.language=?",
                (source["form_id"], source["edition_id"], source["language"]),
            ).fetchone()
        if role is None or role[0] not in {"supporting_input", "schedule"}:
            raise ValueError(f"document {document_id!r} is not a catalogued supporting input or schedule")
        if source_artifact is None:
            raise ValueError(f"document {document_id!r} has no artifact in the selected language")
        if source.get("artifact_sha256") and source["artifact_sha256"] != source_artifact[0]:
            raise ValueError(f"document {document_id!r} artifact SHA-256 does not match its catalog edition")
        if source_artifact[1] == "standard_print_pdf_candidate":
            readback = read_static_form(
                source["template"], database_path, source["form_id"], source["edition_id"],
                source["language"], field_ids,
            )
        else:
            readback = read_form(
                source["template"], database_path, source["form_id"], source["edition_id"],
                source["language"], field_ids, source.get("artifact_sha256"),
            )
        if any(field["value_status"] != "present" for field in readback["fields"]):
            raise ValueError(f"supporting document {document_id!r} has blank or unresolved selected fields")
        fields = {field["field_id"]: field for field in readback["fields"]}
        read_sources[document_id] = {
            "fields": fields,
            "form_id": source["form_id"],
            "edition_id": source["edition_id"],
            "language": source["language"],
        }
        source_reports.append({
            "document_id": document_id,
            "form_id": source["form_id"],
            "edition_id": source["edition_id"],
            "language": source["language"],
            "path": str(source["template"]),
            "sha256": readback["document"]["sha256"],
            "readback": {field_id: field["value"] for field_id, field in fields.items()},
            "status": readback["status"],
        })
    for document in validated_documents:
        if document["document_id"] in read_sources:
            raise ValueError(f"generated document ID {document['document_id']!r} is already in use")
        contract = describe_form(
            database_path, document["form_id"], document["language"], document["edition_id"]
        )
        fields = {
            field["field_id"]: {
                "field_id": field["field_id"],
                "printed_identifier": field["printed_identifier"],
                "identifier_kind": field["identifier_kind"],
                "value": document["values"][field["field_id"]],
            }
            for field in contract["semantic_fields"]
            if field["field_id"] in document["values"]
        }
        read_sources[document["document_id"]] = {
            "fields": fields,
            "form_id": document["form_id"],
            "edition_id": document["edition_id"],
            "language": document["language"],
            "source_kind": "generated_document_request_values_verified_on_write",
            "output_values": document["values"],
        }
    if any(
        isinstance(transfer, dict) and transfer.get("source_document_id") == "primary-return"
        for transfer in transfers
    ):
        with sqlite3.connect(database_path) as db:
            primary_role = db.execute(
                "SELECT f.role FROM forms f JOIN editions e ON e.form_id=f.form_id "
                "WHERE f.form_id=? AND e.edition_id=?",
                (request["form_id"], request["edition_id"]),
            ).fetchone()
        if primary_role is None or primary_role[0] != "return":
            raise ValueError("primary-return transfers require the package's primary document to be a return")
        primary_contract = describe_form(
            database_path, request["form_id"], request["language"], request["edition_id"]
        )
        primary_fields = {
            field["field_id"]: {
                "field_id": field["field_id"],
                "printed_identifier": field["printed_identifier"],
                "identifier_kind": field["identifier_kind"],
                "value": values[field["field_id"]],
            }
            for field in primary_contract["semantic_fields"]
            if field["field_id"] in values
        }
        read_sources["primary-return"] = {
            "fields": primary_fields,
            "form_id": request["form_id"],
            "edition_id": request["edition_id"],
            "language": request["language"],
            "output_values": values,
        }
    transfer_reports = []
    for transfer in transfers:
        base_keys = {"source_document_id", "source_field_id", "target_field_id"}
        keyed_keys = {"source_identifier_field_id", "source_identifier_value"}
        optional_keys = keyed_keys | {"target_form_id"}
        if (
            not isinstance(transfer, dict)
            or not base_keys <= transfer.keys()
            or transfer.keys() - base_keys - optional_keys
            or bool(transfer.keys() & keyed_keys) != (keyed_keys <= transfer.keys())
            or any(not isinstance(value, str) for value in transfer.values())
        ):
            raise ValueError("each transfer must name source_document_id, source_field_id, target_field_id, and an optional complete source identifier pair")
        source = read_sources.get(transfer["source_document_id"])
        if source is None:
            raise ValueError(f"transfer references unknown supporting document {transfer['source_document_id']!r}")
        source_field = source["fields"].get(transfer["source_field_id"])
        if source_field is None:
            raise ValueError(f"transfer source field {transfer['source_field_id']!r} was not selected for reading")
        if "source_identifier_field_id" in transfer:
            key_field = source["fields"].get(transfer["source_identifier_field_id"])
            if key_field is None:
                raise ValueError("transfer source identifier field was not selected for reading")
            if (
                source_field.get("identifier_kind") != "other_information_slot"
                or source_field.get("field_id", "").split(":")[-2] != "0"
                or key_field.get("identifier_kind") != "other_information_slot"
                or source_field.get("field_id", "").split(":")[-4] != "other_information_amount_slot"
                or key_field.get("field_id", "").split(":")[-4] != "other_information_code_slot"
                or source_field.get("printed_identifier") != key_field.get("printed_identifier")
            ):
                raise ValueError("dynamic source identifier and amount must be the matching T4/T4A other-information row")
            key_value = source.get("output_values", {}).get(
                transfer["source_identifier_field_id"], key_field["value"]
            )
            if key_value != transfer["source_identifier_value"]:
                raise ValueError("dynamic source row code does not match the requested CRA box identifier")
            cross_reference_identifier = transfer["source_identifier_value"]
            cross_reference_kind = "box"
        else:
            if not source_field.get("printed_identifier") or not source_field.get("identifier_kind"):
                raise ValueError("transfer source field has no normalized printed identifier")
            cross_reference_identifier = source_field["printed_identifier"]
            cross_reference_kind = source_field["identifier_kind"]
        target_form_id = transfer.get("target_form_id", request["form_id"])
        target_output = None
        if target_form_id == request["form_id"]:
            target_edition_id = request["edition_id"]
            target_values = values
        else:
            matching_outputs = [
                output for output in [*validated_schedules, *validated_documents]
                if output["form_id"] == target_form_id
            ]
            if len(matching_outputs) > 1:
                raise ValueError(f"transfer target form {target_form_id!r} has multiple generated editions")
            target_output = matching_outputs[0] if matching_outputs else None
            if target_output is None:
                raise ValueError(f"transfer target form {target_form_id!r} is not a generated return, schedule, or worksheet")
            target_edition_id = target_output["edition_id"]
            target_values = target_output["values"]
        with sqlite3.connect(database_path) as db:
            target_reference = db.execute(
                "SELECT r.sha256, r.language, r.relationship, r.evidence_text, "
                "r.source_template_path, NULL, r.source_identifier, s.identifier_kind, "
                "r.target_form_id, r.target_identifier, r.target_identifier_kind FROM field_bindings b "
                "JOIN semantic_fields s ON s.field_id=b.field_id "
                "JOIN artifacts a ON a.sha256=b.sha256 "
                "JOIN editions e ON e.edition_id=a.edition_id "
                "JOIN field_references r ON r.sha256=b.sha256 AND r.source_template_path=b.template_path "
                "WHERE e.form_id=? AND e.edition_id=? AND a.language=? AND s.field_id=? "
                "AND r.source_identifier=s.printed_identifier AND r.target_form_id=? "
                "AND r.target_identifier=? AND r.target_identifier_kind=? "
                "AND r.relationship='supported_by' LIMIT 1",
                (
                    target_form_id, target_edition_id, request["language"],
                    transfer["target_field_id"], source["form_id"],
                    cross_reference_identifier, cross_reference_kind,
                ),
            ).fetchone()
            if target_reference is None:
                # Some official worksheets state their destination directly
                # (“enter this amount on line … of Form …”). Accept that
                # writes_to reference only when it resolves to an exact
                # catalogued target field.
                target_reference = db.execute(
                    "SELECT r.sha256, r.language, r.relationship, r.evidence_text, "
                    "r.source_template_path, NULL, r.source_identifier, ss.identifier_kind, "
                    "r.target_form_id, r.target_identifier, r.target_identifier_kind FROM field_references r "
                    "JOIN field_bindings sb ON sb.sha256=r.sha256 "
                    "AND sb.template_path=r.source_template_path "
                    "JOIN semantic_fields ss ON ss.field_id=sb.field_id "
                    "JOIN artifacts sa ON sa.sha256=r.sha256 "
                    "JOIN editions se ON se.edition_id=sa.edition_id "
                    "JOIN field_bindings tb ON tb.field_id=? "
                    "JOIN artifacts ta ON ta.sha256=tb.sha256 "
                    "JOIN editions te ON te.edition_id=ta.edition_id "
                    "JOIN semantic_fields ts ON ts.field_id=tb.field_id "
                    "WHERE sb.field_id=? AND se.form_id=? AND se.edition_id=? AND sa.language=? "
                    "AND r.source_identifier=? AND (r.target_form_id=? OR "
                    "r.target_form_id=(SELECT family FROM forms WHERE form_id=?)) "
                    "AND r.target_identifier=ts.printed_identifier "
                    "AND r.target_identifier_kind=ts.identifier_kind "
                    "AND r.relationship='writes_to' "
                    "AND te.form_id=? AND te.edition_id=? AND ta.language=? LIMIT 1",
                    (
                        transfer["target_field_id"], source_field["field_id"],
                        source["form_id"], source["edition_id"], source["language"],
                        cross_reference_identifier, target_form_id, target_form_id, target_form_id,
                        target_edition_id, request["language"],
                    ),
                ).fetchone()
            if target_reference is None:
                target_reference = db.execute(
                    "SELECT r.sha256, r.language, r.relationship, r.evidence_text, NULL, "
                    "r.source_field_id, sc.printed_identifier, sc.identifier_kind, r.target_form_id, "
                    "r.target_identifier, r.target_identifier_kind FROM static_field_references r "
                    "JOIN static_field_candidates sc ON sc.sha256=r.sha256 AND sc.field_id=r.source_field_id "
                    "JOIN artifacts sa ON sa.sha256=r.sha256 "
                    "JOIN editions se ON se.edition_id=sa.edition_id "
                    "JOIN field_bindings tb ON tb.field_id=? "
                    "JOIN artifacts ta ON ta.sha256=tb.sha256 "
                    "JOIN editions te ON te.edition_id=ta.edition_id "
                    "JOIN semantic_fields ts ON ts.field_id=tb.field_id "
                        "WHERE r.source_field_id=? AND se.form_id=? AND se.edition_id=? AND sa.language=? "
                        "AND r.target_identifier=ts.printed_identifier "
                        "AND r.target_identifier_kind=ts.identifier_kind "
                    "AND (r.target_form_id=? OR r.target_form_id=(SELECT family FROM forms WHERE form_id=?)) "
                    "AND r.relationship='writes_to' AND te.form_id=? AND te.edition_id=? "
                    "AND ta.language=? AND ts.printed_identifier=r.target_identifier "
                    "AND ts.identifier_kind=r.target_identifier_kind LIMIT 1",
                    (
                            transfer["target_field_id"], source_field["field_id"],
                            source["form_id"], source["edition_id"], source["language"],
                            target_form_id, target_form_id, target_form_id, target_edition_id, request["language"],
                    ),
                ).fetchone()
        if target_reference is None:
            raise ValueError("transfer does not match a sourced field cross-reference in the catalog")
        transferred_value = source.get("output_values", {}).get(
            transfer["source_field_id"], source_field["value"]
        )
        target_id = transfer["target_field_id"]
        if target_id in target_values and target_values[target_id] != transferred_value:
            raise ValueError(f"transfer conflicts with explicitly supplied value for {target_id!r}")
        target_values[target_id] = transferred_value
        transfer_reports.append({
            **transfer,
            "target_form_id": target_form_id,
            "source_form_id": source["form_id"],
            "value": transferred_value,
            "status": "copied",
            "reference": {
                "artifact_sha256": target_reference[0],
                "language": target_reference[1],
                "relationship": target_reference[2],
                "evidence_text": target_reference[3],
                "assertion_template_path": target_reference[4],
                "source_field_id": target_reference[5],
                "source_identifier": target_reference[6],
                "source_identifier_kind": target_reference[7],
                "target_form_id": target_reference[8],
                "target_identifier": target_reference[9],
                "target_identifier_kind": target_reference[10],
            },
        })
    if not values:
        raise ValueError("package request must provide return values or at least one transfer")
    template = Path(request["template"])
    output = Path(request["output"])
    staged: list[tuple[Path, Path, dict[str, Any], str]] = []
    try:
        documents = [{
            "form_id": request["form_id"], "edition_id": request["edition_id"],
            "language": request["language"], "template": request["template"],
            "output": request["output"], "values": values,
            "artifact_sha256": request.get("artifact_sha256"), "role": "return",
        }, *[
            {**schedule, "role": "schedule"} for schedule in validated_schedules
        ], *[
            document for document in validated_documents
        ]]
        reports = []
        for document in documents:
            destination = Path(document["output"])
            destination.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=destination.parent, prefix=f".{destination.name}.", suffix=".stage", delete=False) as temp:
                stage_path = Path(temp.name)
            stage_path.unlink()
            try:
                fill_report = fill_form(
                    document["template"], document["values"], stage_path, database_path,
                    document["form_id"], document["edition_id"], document["language"],
                    document.get("artifact_sha256"),
                )
            except Exception:
                stage_path.unlink(missing_ok=True)
                raise
            digest = hashlib.sha256(stage_path.read_bytes()).hexdigest()
            staged.append((stage_path, destination, document, digest))
            reports.append({
                "form_id": document["form_id"], "edition_id": document["edition_id"],
                "language": document["language"], "path": str(destination), "sha256": digest,
                "template_sha256": fill_report["document"]["template_sha256"],
                "mapping_sha256": fill_report["document"]["mapping_sha256"],
                "signature_policy": fill_report["document"]["signature_policy"],
                "signature_evidence": fill_report["document"]["signature_evidence"],
                "written": fill_report["written"], "readback": fill_report["readback"],
                "field_accounting": fill_report["field_accounting"],
                "appearance_status": fill_report["appearance_status"], "status": fill_report["status"],
                "role": document["role"],
            })
        _install_staged_outputs(staged)
    finally:
        for stage_path, _destination, _document, _digest in staged:
            stage_path.unlink(missing_ok=True)
    return {
        "contract_version": "2",
        "operation": "fill_package",
        "status": "partial_package_filled",
        "context": context,
        "primary_return": inventory["primary_return"],
        "generated_documents": reports,
        "source_documents": source_reports,
        "transfers": transfer_reports,
        "dependencies": inventory["dependencies"],
        "applicability_status": "not_evaluated",
        "tax_validation_status": "not_implemented",
    }
