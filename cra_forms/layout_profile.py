"""Load bilingual, source-pinned layout profiles for non-fillable CRA outputs."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any

from .ingest import _initialize


_LANGUAGES = {"en", "fr"}
_VALUE_TYPES = {
    "boolean", "date", "decimal", "enum", "identifier", "integer", "text", "year", "object",
}


def _canonical_sha256(value: Any) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def _require_text(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be non-empty text")
    return value


def _validate_profile(profile: dict[str, Any]) -> None:
    required = {
        "profile_id", "family", "document_type", "role", "fill_supported",
        "geometry_status", "source_date", "localizations", "sections",
    }
    if not isinstance(profile, dict) or not required <= profile.keys():
        raise ValueError("layout profile is missing required properties")
    _require_text(profile["profile_id"], "profile_id")
    if profile["family"] not in {"T1", "T2"}:
        raise ValueError("layout profile family must be T1 or T2")
    for key in ("document_type", "role", "geometry_status", "source_date"):
        _require_text(profile[key], key)
    if profile["fill_supported"] is not False:
        raise ValueError("non-form layout profiles must explicitly set fill_supported to false")
    localizations = profile["localizations"]
    if not isinstance(localizations, dict) or set(localizations) != _LANGUAGES:
        raise ValueError("layout profiles require exactly English and French localizations")
    for language, localization in localizations.items():
        if not isinstance(localization, dict):
            raise ValueError(f"{language} localization must be an object")
        for key in ("title", "purpose", "source_url", "source_date", "illustration_url", "illustration_alt"):
            _require_text(localization.get(key), f"{language}.{key}")
        evidence = localization.get("source_evidence")
        if not isinstance(evidence, list) or not evidence or any(
            not isinstance(item, str) or not item.strip() for item in evidence
        ):
            raise ValueError(f"{language}.source_evidence must be a non-empty text list")
    sections = profile["sections"]
    if not isinstance(sections, list) or not sections:
        raise ValueError("layout profile must contain sections")
    section_keys: set[str] = set()
    field_keys: set[str] = set()
    for order, section in enumerate(sections):
        if not isinstance(section, dict):
            raise ValueError("each layout section must be an object")
        for key in ("section_key", "location_hint", "geometry_status"):
            _require_text(section.get(key), f"section.{key}")
        if section["section_key"] in section_keys:
            raise ValueError("layout section keys must be unique")
        section_keys.add(section["section_key"])
        if section.get("display_order") != order:
            raise ValueError("layout sections must use contiguous display_order values")
        if not isinstance(section.get("optional"), bool):
            raise ValueError("section optional must be Boolean")
        if set(section.get("localizations", {})) != _LANGUAGES:
            raise ValueError("every section requires English and French localizations")
        for language, localization in section["localizations"].items():
            _require_text(localization.get("title"), f"{section['section_key']}.{language}.title")
            _require_text(localization.get("description"), f"{section['section_key']}.{language}.description")
        fields = section.get("fields")
        if not isinstance(fields, list):
            raise ValueError("each layout section requires a fields list")
        for field in fields:
            if not isinstance(field, dict):
                raise ValueError("each layout field must be an object")
            for key in ("field_key", "value_type", "cardinality", "sensitivity", "location_hint", "geometry_status"):
                _require_text(field.get(key), f"field.{key}")
            if field["field_key"] in field_keys:
                raise ValueError("layout field keys must be globally unique")
            field_keys.add(field["field_key"])
            if field["value_type"] not in _VALUE_TYPES:
                raise ValueError(f"unsupported value_type {field['value_type']!r}")
            if field["cardinality"] not in {"one", "optional", "repeating"}:
                raise ValueError("field cardinality must be one, optional, or repeating")
            pattern = field.get("normalization_pattern")
            if pattern is not None:
                _require_text(pattern, "field.normalization_pattern")
            if field.get("currency") is not None:
                _require_text(field["currency"], "field.currency")
            options = field.get("options", [])
            if field["value_type"] == "enum":
                if not isinstance(options, list) or not options:
                    raise ValueError("enum layout fields require localized options")
                option_values: set[str] = set()
                for option in options:
                    _require_text(option.get("value"), "enum option value")
                    if option["value"] in option_values:
                        raise ValueError("enum option values must be unique")
                    option_values.add(option["value"])
                    if set(option.get("localizations", {})) != _LANGUAGES:
                        raise ValueError("enum options require English and French labels")
                    for language, localization in option["localizations"].items():
                        _require_text(localization.get("label"), f"{language} enum option label")
            elif options:
                raise ValueError("only enum layout fields may declare options")
            item_fields = field.get("item_fields", [])
            if field["value_type"] == "object" and field["cardinality"] == "repeating":
                if not isinstance(item_fields, list) or not item_fields:
                    raise ValueError("repeating object layout fields require item_fields")
                item_keys: set[str] = set()
                for item_field in item_fields:
                    _require_text(item_field.get("item_key"), "object item_key")
                    if item_field["item_key"] in item_keys:
                        raise ValueError("object item keys must be unique")
                    item_keys.add(item_field["item_key"])
                    if item_field.get("value_type") not in _VALUE_TYPES - {"object"}:
                        raise ValueError("object item field uses an unsupported value_type")
                    if set(item_field.get("localizations", {})) != _LANGUAGES:
                        raise ValueError("object item fields require English and French localizations")
                    for language, localization in item_field["localizations"].items():
                        for key in ("label", "description"):
                            _require_text(localization.get(key), f"{language} object item {key}")
                    if item_field.get("currency") is not None:
                        _require_text(item_field["currency"], "object item currency")
                    if item_field.get("normalization_pattern") is not None:
                        _require_text(item_field["normalization_pattern"], "object item normalization_pattern")
            elif item_fields:
                raise ValueError("item_fields are valid only for repeating object layout fields")
            if set(field.get("localizations", {})) != _LANGUAGES:
                raise ValueError("every layout field requires English and French localizations")
            for language, localization in field["localizations"].items():
                for key in ("label", "description", "label_status"):
                    _require_text(localization.get(key), f"{field['field_key']}.{language}.{key}")


def ingest_layout_profile(profile_path: str | Path, database_path: str | Path) -> dict[str, Any]:
    """Validate and load a bilingual NOA-style layout profile into SQLite."""
    profile = json.loads(Path(profile_path).read_text(encoding="utf-8"))
    _validate_profile(profile)
    profile_sha256 = _canonical_sha256(profile)
    database_path = Path(database_path)
    database_path.parent.mkdir(parents=True, exist_ok=True)
    field_count = sum(len(section["fields"]) for section in profile["sections"])
    with sqlite3.connect(database_path) as db:
        db.execute("PRAGMA foreign_keys = ON")
        _initialize(db)
        field_columns = {row[1] for row in db.execute("PRAGMA table_info(document_layout_fields)")}
        if "currency" not in field_columns:
            db.execute("ALTER TABLE document_layout_fields ADD COLUMN currency TEXT")
        localization_columns = {
            row[1] for row in db.execute("PRAGMA table_info(document_layout_profile_localizations)")
        }
        if "illustration_url" not in localization_columns:
            db.execute(
                "ALTER TABLE document_layout_profile_localizations "
                "ADD COLUMN illustration_url TEXT NOT NULL DEFAULT ''"
            )
        if "illustration_alt" not in localization_columns:
            db.execute(
                "ALTER TABLE document_layout_profile_localizations "
                "ADD COLUMN illustration_alt TEXT NOT NULL DEFAULT ''"
            )
        db.execute(
            "INSERT INTO document_layout_profiles(profile_id,family,document_type,role,fill_supported,"
            "geometry_status,source_date,profile_sha256,notes_json) VALUES (?,?,?,?,?,?,?,?,?) "
            "ON CONFLICT(profile_id) DO UPDATE SET family=excluded.family,document_type=excluded.document_type,"
            "role=excluded.role,fill_supported=excluded.fill_supported,geometry_status=excluded.geometry_status,"
            "source_date=excluded.source_date,profile_sha256=excluded.profile_sha256,notes_json=excluded.notes_json",
            (profile["profile_id"], profile["family"], profile["document_type"], profile["role"], 0,
             profile["geometry_status"], profile["source_date"], profile_sha256,
             json.dumps(profile.get("notes", []), ensure_ascii=False, sort_keys=True)),
        )
        for table in (
            "document_layout_field_option_localizations", "document_layout_field_options",
            "document_layout_item_field_localizations", "document_layout_item_fields",
            "document_layout_field_localizations", "document_layout_fields",
            "document_layout_section_localizations", "document_layout_sections",
            "document_layout_profile_localizations",
        ):
            db.execute(f"DELETE FROM {table} WHERE profile_id=?", (profile["profile_id"],))
        for language, localization in profile["localizations"].items():
            source_snapshot_sha256 = _canonical_sha256(localization["source_evidence"])
            db.execute(
                "INSERT INTO document_layout_profile_localizations(profile_id,language,title,purpose,source_url,"
                "illustration_url,illustration_alt,source_snapshot_sha256,review_status) VALUES (?,?,?,?,?,?,?,?,?)",
                (profile["profile_id"], language, localization["title"], localization["purpose"],
                 localization["source_url"], localization["illustration_url"],
                 localization["illustration_alt"], source_snapshot_sha256, "source_reviewed"),
            )
        for section in profile["sections"]:
            db.execute(
                "INSERT INTO document_layout_sections(profile_id,section_key,display_order,optional,location_hint,"
                "geometry_status) VALUES (?,?,?,?,?,?)",
                (profile["profile_id"], section["section_key"], section["display_order"],
                 int(section["optional"]), section["location_hint"], section["geometry_status"]),
            )
            for language, localization in section["localizations"].items():
                db.execute(
                    "INSERT INTO document_layout_section_localizations(profile_id,section_key,language,title,"
                    "description) VALUES (?,?,?,?,?)",
                    (profile["profile_id"], section["section_key"], language,
                     localization["title"], localization["description"]),
                )
            for field in section["fields"]:
                db.execute(
                    "INSERT INTO document_layout_fields(profile_id,field_key,section_key,value_type,cardinality,"
                    "sensitivity,normalization_pattern,currency,location_hint,geometry_status) VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (profile["profile_id"], field["field_key"], section["section_key"], field["value_type"],
                     field["cardinality"], field["sensitivity"], field.get("normalization_pattern"),
                     field.get("currency"), field["location_hint"], field["geometry_status"]),
                )
                for language, localization in field["localizations"].items():
                    db.execute(
                        "INSERT INTO document_layout_field_localizations(profile_id,field_key,language,label,"
                        "description,label_status) VALUES (?,?,?,?,?,?)",
                        (profile["profile_id"], field["field_key"], language, localization["label"],
                         localization["description"], localization["label_status"]),
                    )
                for index, option in enumerate(field.get("options", [])):
                    db.execute(
                        "INSERT INTO document_layout_field_options(profile_id,field_key,option_index,option_value) "
                        "VALUES (?,?,?,?)",
                        (profile["profile_id"], field["field_key"], index, option["value"]),
                    )
                    for language, localization in option["localizations"].items():
                        db.execute(
                            "INSERT INTO document_layout_field_option_localizations(profile_id,field_key,"
                            "option_index,language,label) VALUES (?,?,?,?,?)",
                            (profile["profile_id"], field["field_key"], index, language, localization["label"]),
                        )
                for item_field in field.get("item_fields", []):
                    db.execute(
                        "INSERT INTO document_layout_item_fields(profile_id,parent_field_key,item_key,value_type,"
                        "normalization_pattern,currency) VALUES (?,?,?,?,?,?)",
                        (profile["profile_id"], field["field_key"], item_field["item_key"],
                         item_field["value_type"], item_field.get("normalization_pattern"),
                         item_field.get("currency")),
                    )
                    for language, localization in item_field["localizations"].items():
                        db.execute(
                            "INSERT INTO document_layout_item_field_localizations(profile_id,parent_field_key,"
                            "item_key,language,label,description) VALUES (?,?,?,?,?,?)",
                            (profile["profile_id"], field["field_key"], item_field["item_key"], language,
                             localization["label"], localization["description"]),
                        )
        violations = db.execute("PRAGMA foreign_key_check").fetchall()
        if violations:
            raise ValueError(f"layout profile load produced {len(violations)} foreign-key violations")
    return {
        "contract_version": "1",
        "operation": "ingest_layout_profile",
        "status": "catalogued_layout_profile",
        "profile_id": profile["profile_id"],
        "profile_sha256": profile_sha256,
        "language_count": 2,
        "section_count": len(profile["sections"]),
        "field_count": field_count,
        "fill_supported": False,
        "geometry_status": profile["geometry_status"],
    }


def describe_layout_profile(database_path: str | Path, profile_id: str) -> dict[str, Any]:
    """Return normalized layout profile fields in an agent-readable contract."""
    with sqlite3.connect(database_path) as db:
        db.row_factory = sqlite3.Row
        profile = db.execute(
            "SELECT profile_id,family,document_type,role,fill_supported,geometry_status,source_date,profile_sha256,notes_json "
            "FROM document_layout_profiles WHERE profile_id=?", (profile_id,),
        ).fetchone()
        if profile is None:
            raise ValueError(f"unknown document layout profile {profile_id!r}")
        localizations = db.execute(
            "SELECT language,title,purpose,source_url,illustration_url,illustration_alt,source_snapshot_sha256,review_status "
            "FROM document_layout_profile_localizations WHERE profile_id=? ORDER BY language", (profile_id,),
        ).fetchall()
        sections = db.execute(
            "SELECT section_key,display_order,optional,location_hint,geometry_status "
            "FROM document_layout_sections WHERE profile_id=? ORDER BY display_order", (profile_id,),
        ).fetchall()
        output_sections = []
        for section in sections:
            section_data = dict(section)
            section_data["optional"] = bool(section_data["optional"])
            section_data["localizations"] = {
                row[0]: {"title": row[1], "description": row[2]}
                for row in db.execute(
                    "SELECT language,title,description FROM document_layout_section_localizations "
                    "WHERE profile_id=? AND section_key=? ORDER BY language",
                    (profile_id, section["section_key"]),
                )
            }
            fields = db.execute(
                "SELECT field_key,value_type,cardinality,sensitivity,normalization_pattern,currency,location_hint,geometry_status "
                "FROM document_layout_fields WHERE profile_id=? AND section_key=? ORDER BY field_key",
                (profile_id, section["section_key"]),
            ).fetchall()
            section_data["fields"] = []
            for field in fields:
                field_data = dict(field)
                field_data["localizations"] = {
                    row[0]: {"label": row[1], "description": row[2], "label_status": row[3]}
                    for row in db.execute(
                        "SELECT language,label,description,label_status FROM document_layout_field_localizations "
                        "WHERE profile_id=? AND field_key=? ORDER BY language",
                        (profile_id, field["field_key"]),
                    )
                }
                field_data["options"] = []
                for option in db.execute(
                    "SELECT option_index,option_value FROM document_layout_field_options "
                    "WHERE profile_id=? AND field_key=? ORDER BY option_index",
                    (profile_id, field["field_key"]),
                ):
                    field_data["options"].append({
                        "value": option[1],
                        "localizations": {
                            row[0]: {"label": row[1]}
                            for row in db.execute(
                                "SELECT language,label FROM document_layout_field_option_localizations "
                                "WHERE profile_id=? AND field_key=? AND option_index=? ORDER BY language",
                                (profile_id, field["field_key"], option[0]),
                            )
                        },
                    })
                field_data["item_fields"] = []
                for item_field in db.execute(
                    "SELECT item_key,value_type,normalization_pattern,currency "
                    "FROM document_layout_item_fields WHERE profile_id=? AND parent_field_key=? ORDER BY item_key",
                    (profile_id, field["field_key"]),
                ):
                    field_data["item_fields"].append({
                        "item_key": item_field[0], "value_type": item_field[1],
                        "normalization_pattern": item_field[2], "currency": item_field[3],
                        "localizations": {
                            row[0]: {"label": row[1], "description": row[2]}
                            for row in db.execute(
                                "SELECT language,label,description FROM document_layout_item_field_localizations "
                                "WHERE profile_id=? AND parent_field_key=? AND item_key=? ORDER BY language",
                                (profile_id, field["field_key"], item_field[0]),
                            )
                        },
                    })
                section_data["fields"].append(field_data)
            output_sections.append(section_data)
    profile_data = dict(profile)
    profile_data["notes"] = json.loads(profile_data.pop("notes_json"))
    return {
        "contract_version": "1", "operation": "describe_layout_profile",
        "profile": profile_data,
        "localizations": [dict(item) for item in localizations],
        "sections": output_sections,
    }
