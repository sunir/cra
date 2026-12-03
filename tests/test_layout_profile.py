from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "data/sources/noa/individual-noa-layout-v1.json"


def _run_cli(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "cra_forms", *args],
        cwd=ROOT, capture_output=True, text=True, check=check,
    )


def test_noa_layout_profile_ingests_and_describes_bilingually(tmp_path: Path) -> None:
    database = tmp_path / "noa-layout.sqlite"
    loaded = _run_cli(
        "ingest-layout-profile", "--profile", str(PROFILE), "--database", str(database),
    )
    result = json.loads(loaded.stdout)
    assert result["status"] == "catalogued_layout_profile"
    assert result["profile_id"] == "T1-NOA-INDIVIDUAL"
    assert result["language_count"] == 2
    assert result["section_count"] == 9
    assert result["field_count"] == 24
    assert result["fill_supported"] is False
    assert result["geometry_status"] == "official_guide_and_partial_locator_illustration_only"

    # Re-ingestion is idempotent: the normalized profile is replaced as one unit.
    _run_cli("ingest-layout-profile", "--profile", str(PROFILE), "--database", str(database))
    described = _run_cli(
        "describe-layout-profile", "--profile-id", "T1-NOA-INDIVIDUAL", "--database", str(database),
    )
    contract = json.loads(described.stdout)
    assert contract["operation"] == "describe_layout_profile"
    assert {item["language"] for item in contract["localizations"]} == {"en", "fr"}
    assert {
        item["language"]: item["illustration_url"] for item in contract["localizations"]
    } == {
        "en": "https://www.canada.ca/content/dam/cra-arc/serv-info/eservices/noa-letter-info-en.jpg",
        "fr": "https://www.canada.ca/content/dam/cra-arc/serv-info/eservices/noa-letter-info-fr.jpg",
    }
    assert len(contract["sections"]) == 9
    fields = [field for section in contract["sections"] for field in section["fields"]]
    assert len(fields) == 24
    assert all(set(field["localizations"]) == {"en", "fr"} for field in fields)
    assert all(field["geometry_status"] == "not_available_without_public_blank_notice_pdf"
               for field in fields)
    assert all("bbox" not in field for field in fields)
    by_key = {field["field_key"]: field for field in fields}
    assert by_key["netfile_access_code"]["normalization_pattern"] == "^[A-Z0-9]{8}$"
    assert by_key["netfile_access_code"]["sensitivity"] == "authentication_secret"
    assert by_key["assessed_line_amounts"]["cardinality"] == "repeating"
    assert by_key["assessed_line_amounts"]["value_type"] == "object"
    item_fields = {item["item_key"]: item for item in by_key["assessed_line_amounts"]["item_fields"]}
    assert item_fields["tax_line_number"]["value_type"] == "identifier"
    assert item_fields["assessed_amount"]["value_type"] == "decimal"
    assert item_fields["assessed_amount"]["currency"] == "CAD"
    assert [option["value"] for option in by_key["account_outcome"]["options"]] == [
        "refund", "amount_due", "nil",
    ]
    assert by_key["account_outcome"]["options"][2]["localizations"]["fr"]["label"] == "Solde : Néant"
    assert by_key["account_summary_amount"]["currency"] == "CAD"
    assert by_key["fhsa_participation_room"]["localizations"]["fr"]["label"] == "Droits de participation au CELIAPP"

    with sqlite3.connect(database) as db:
        assert db.execute("SELECT count(*) FROM document_layout_profiles").fetchone() == (1,)
        assert db.execute("SELECT count(*) FROM document_layout_sections").fetchone() == (9,)
        assert db.execute("SELECT count(*) FROM document_layout_fields").fetchone() == (24,)
        assert db.execute("SELECT count(*) FROM document_layout_field_localizations").fetchone() == (48,)
        assert db.execute("SELECT count(*) FROM document_layout_field_options").fetchone() == (3,)
        assert db.execute("SELECT count(*) FROM document_layout_field_option_localizations").fetchone() == (6,)
        assert db.execute("SELECT count(*) FROM document_layout_item_fields").fetchone() == (2,)
        assert db.execute("SELECT count(*) FROM document_layout_item_field_localizations").fetchone() == (4,)
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_noa_layout_profile_rejects_a_missing_language_or_fill_support(tmp_path: Path) -> None:
    profile = json.loads(PROFILE.read_text(encoding="utf-8"))
    del profile["localizations"]["fr"]
    invalid = tmp_path / "invalid-profile.json"
    invalid.write_text(json.dumps(profile), encoding="utf-8")
    database = tmp_path / "invalid.sqlite"
    result = _run_cli(
        "ingest-layout-profile", "--profile", str(invalid), "--database", str(database), check=False,
    )
    assert result.returncode == 2
    error = json.loads(result.stderr)["error"]
    assert error["code"] == "INVALID_INPUT"
    assert "exactly English and French" in error["message"]

    profile = json.loads(PROFILE.read_text(encoding="utf-8"))
    profile["fill_supported"] = True
    invalid.write_text(json.dumps(profile), encoding="utf-8")
    result = _run_cli(
        "ingest-layout-profile", "--profile", str(invalid), "--database", str(database), check=False,
    )
    assert result.returncode == 2
    assert "fill_supported to false" in json.loads(result.stderr)["error"]["message"]
