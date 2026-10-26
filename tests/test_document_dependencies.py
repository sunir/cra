"""Explicit T2 schedule references retain evidence and resolve as forms arrive."""

import json
import hashlib
import copy
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from cra_forms.catalog import describe_form
from cra_forms.discover import (
    apply_schedule_publication_evidence,
    discover_t2_schedule_inventory,
    extract_landing_page,
    manifest_from_t2_schedule_inventory,
)
from cra_forms.ingest import _CONDITION_PREFIX, ingest_pdf
from cra_forms.schema_validation import validate_contract


ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("If yes, complete and attach Schedule 24.", "If yes"),
        ("If no, complete Schedule 91.", "If no"),
        ("Si oui, joignez l'annexe 100.", "Si oui"),
        ("Si non, joignez l'annexe 100.", "Si non"),
        ("Dans l’affirmative, joignez l'annexe 100.", "Dans l’affirmative"),
        ("Dans la négative, joignez l'annexe 100.", "Dans la négative"),
    ],
)
def test_conditional_rule_prefix_recognizes_official_language_phrasing(line, expected):
    match = _CONDITION_PREFIX.match(line)
    assert match is not None
    assert match.group(1) == expected


def test_t2_gifi_schedule_mentions_are_sourced_and_resolve_incrementally(tmp_path):
    database = tmp_path / "catalog.sqlite"
    t2_path = ROOT / "data/sources/t2/t2-fill-26e.pdf"
    t2_manifest = json.loads(t2_path.with_suffix(".manifest.json").read_text())
    t2_result = ingest_pdf(t2_path, t2_manifest, database)
    t2_fr_path = ROOT / "data/sources/t2/t2-fill-26f.pdf"
    t2_fr_manifest = json.loads(t2_fr_path.with_suffix(".manifest.json").read_text())
    t2_fr_result = ingest_pdf(t2_fr_path, t2_fr_manifest, database)

    with sqlite3.connect(database) as db:
        gifi_mentions = db.execute(
            "SELECT target_form_id, target_form_id_candidate, relationship, resolution_status, "
            "language, source_page_index, evidence_text, extraction_method "
            "FROM document_dependencies WHERE source_sha256=? AND target_form_id_candidate IN "
            "('T2SCH100', 'T2SCH125', 'T2SCH141') ORDER BY target_form_id_candidate",
            (t2_result["sha256"],),
        ).fetchall()
    assert gifi_mentions == [
        (None, "T2SCH100", "uses", "target_not_ingested", "en", 1,
         "Financial statement information: Use GIFI schedules 100, 125, and 141.",
         "t2-schedule-reference-line-v1"),
        (None, "T2SCH125", "uses", "target_not_ingested", "en", 1,
         "Financial statement information: Use GIFI schedules 100, 125, and 141.",
         "t2-schedule-reference-line-v1"),
        (None, "T2SCH141", "uses", "target_not_ingested", "en", 1,
         "Financial statement information: Use GIFI schedules 100, 125, and 141.",
         "t2-schedule-reference-line-v1"),
    ]

    with sqlite3.connect(database) as db:
        french_mentions = db.execute(
            "SELECT target_form_id_candidate, relationship, resolution_status, language, "
            "source_page_index, evidence_text FROM document_dependencies "
            "WHERE source_sha256=? AND target_form_id_candidate IN "
            "('T2SCH100', 'T2SCH125', 'T2SCH141') ORDER BY target_form_id_candidate",
            (t2_fr_result["sha256"],),
        ).fetchall()
    assert french_mentions == [
        ("T2SCH100", "uses", "target_not_ingested", "fr", 1,
         "Renseignements des états financiers : utilisez les annexes 100, 125 et 141 de l'IGRF."),
        ("T2SCH125", "uses", "target_not_ingested", "fr", 1,
         "Renseignements des états financiers : utilisez les annexes 100, 125 et 141 de l'IGRF."),
        ("T2SCH141", "uses", "target_not_ingested", "fr", 1,
         "Renseignements des états financiers : utilisez les annexes 100, 125 et 141 de l'IGRF."),
    ]

    schedule_path = ROOT / "data/sources/t2-schedules/t2sch100-fill-20e.pdf"
    schedule_manifest = json.loads(schedule_path.with_suffix(".manifest.json").read_text())
    ingest_pdf(schedule_path, schedule_manifest, database)

    with sqlite3.connect(database) as db:
        resolved = db.execute(
            "SELECT d.target_form_id, d.resolution_status, l.title "
            "FROM document_dependencies d JOIN form_localizations l "
            "ON l.form_id=d.target_form_id AND l.language=d.language "
            "WHERE d.source_sha256=? AND d.target_form_id_candidate='T2SCH100'",
            (t2_result["sha256"],),
        ).fetchone()
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []

    assert resolved == (
        "T2SCH100", "catalogued", "Balance Sheet Information – Schedule 100"
    )
    contract = describe_form(database, "T2", "en", t2_manifest["edition"])
    dependency = next(item for item in contract["dependencies"] if item["target_form_id_candidate"] == "T2SCH100")
    assert dependency["target_form_id"] == "T2SCH100"
    assert dependency["logic_status"] == "written_only"
    assert dependency["evidence_text"].startswith("Financial statement information:")
    conditional_rules = [
        rule for rule in contract["rules"]
        if rule["rule_kind"] == "conditional_schedule_attachment"
    ]
    assert len(conditional_rules) == 3
    assert all(rule["rule_kind"] == "conditional_schedule_attachment" for rule in conditional_rules)
    assert all(rule["logic_status"] == "written_only" for rule in conditional_rules)
    assert all(rule["condition_text"] == "If yes" for rule in conditional_rules)
    assert {
        target["target_form_id_candidate"]
        for rule in conditional_rules for target in rule["targets"]
    } == {"T2SCH24", "T2SCH91"}


def test_schedule_inventory_joins_bilingual_return_evidence_and_replays_offline(tmp_path, monkeypatch):
    database = tmp_path / "catalog.sqlite"
    for suffix in ("e", "f"):
        path = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
        ingest_pdf(path, json.loads(path.with_suffix(".manifest.json").read_text()), database)

    index_manifests = {}
    for language in ("en", "fr"):
        prefix = "en/revenue-agency" if language == "en" else "fr/agence-revenu"
        base = f"https://www.canada.ca/{prefix}/services/forms-publications/forms/"
        index_manifests[language] = {
            "operation": "discover",
            "seed": {"family": "T2", "language": language,
                     "url": f"https://www.canada.ca/{prefix}/index.html", "sha256": "a" * 64},
            "resources": [
                {"candidate_form_id": form_id, "url": base + form_id.lower() + ".html",
                 "resource_kind": "form_landing_page_candidate", "link_text": form_id,
                 "link_context": "Federal schedules"}
                for form_id in ("T2SCH100", "T2SCH125", "T2SCH130")
            ],
        }

    def fake_discover(url, artifact_dir, *, form_id, family, language, seed_kind):
        title = "Balance Sheet Information – Schedule 100" if form_id == "T2SCH100" else "Income Statement Information"
        html = f"<main><h1>{title}</h1><p>Corporation schedule.</p><a href='https://www.canada.ca/content/dam/cra/form.pdf'>Fillable PDF</a></main>"
        digest = __import__("hashlib").sha256(html.encode()).hexdigest()
        snapshot = tmp_path / f"{digest}.html"
        snapshot.write_text(html)
        result = extract_landing_page(html, url, form_id=form_id, family=family, language=language,
                                      seed_kind=seed_kind, artifact_path=str(snapshot), acquired_at="2026-10-08")
        result["seed"]["byte_size"] = len(html.encode())
        return result

    monkeypatch.setattr("cra_forms.discover.discover_landing_page", fake_discover)
    publication_evidence_path = ROOT / "specs/evidence/t2sch92-publication-evidence.json"
    publication_evidence = json.loads(publication_evidence_path.read_text(encoding="utf-8"))
    result = discover_t2_schedule_inventory(
        database, index_manifests, tmp_path / "unused", publication_evidence=publication_evidence,
    )
    assert result["status"] == "partial_review_required"
    assert len(result["schedules"]) == 28
    by_id = {item["form_id"]: item for item in result["schedules"]}
    schedule100 = by_id["T2SCH100"]
    assert set(schedule100["source_references"]) == {"en", "fr"}
    assert schedule100["languages"]["en"]["landing_page"]["page_metadata"]["title_candidate"] == "Balance Sheet Information – Schedule 100"
    assert schedule100["languages"]["fr"]["landing_page"]["seed"]["language"] == "fr"
    assert all(
        ref["logic_status"] == "written_only"
        for refs in schedule100["source_references"].values() for ref in refs
    )
    schedule92 = by_id["T2SCH92"]
    assert schedule92["status"] == "not_published_by_cra"
    assert schedule92["publication_evidence"]["fillable_pdf_available"] is False
    assert schedule92["publication_evidence"]["fields"] == []
    assert all(
        schedule92["languages"][language]["status"] == "not_published_by_cra"
        and schedule92["languages"][language]["fillable_pdf_available"] is False
        for language in ("en", "fr")
    )
    assert all(
        reference["resolution_status"] == "target_not_published_by_cra"
        for references in schedule92["source_references"].values() for reference in references
    )
    with pytest.raises(ValueError, match="not published by CRA"):
        manifest_from_t2_schedule_inventory(
            result, "T2SCH92", "en", "T2SCH92-current", "https://www.canada.ca/example.pdf",
        )
    tampered_evidence = copy.deepcopy(publication_evidence)
    tampered_evidence["localizations"]["en"]["availability_source"]["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="snapshot hash mismatch"):
        discover_t2_schedule_inventory(
            database, index_manifests, tmp_path / "unused", publication_evidence=tampered_evidence,
        )
    from jsonschema import Draft202012Validator
    schema = json.loads((ROOT / "specs/schemas/t2-schedule-discovery.schema.json").read_text())
    validate_contract(schema, result)
    assert list(Draft202012Validator(schema).iter_errors(result)) == []

    full_index_result = discover_t2_schedule_inventory(
        database, index_manifests, tmp_path / "unused",
        publication_evidence=publication_evidence,
        include_all_indexed_schedules=True,
    )
    validate_contract(schema, full_index_result)
    assert full_index_result["scope"] == "T2_return_references_and_bilingual_official_index_entries"
    indexed_only = next(item for item in full_index_result["schedules"] if item["form_id"] == "T2SCH130")
    assert indexed_only["discovery_basis"] == "official_index_entry"
    assert indexed_only["source_references"] == {}
    referenced = next(item for item in full_index_result["schedules"] if item["form_id"] == "T2SCH100")
    assert referenced["discovery_basis"] == "t2_return_reference"
    assert set(referenced["source_references"]) == {"en", "fr"}
    assert list(Draft202012Validator(schema).iter_errors(full_index_result)) == []

    monkeypatch.setattr("cra_forms.discover.discover_landing_page", lambda *a, **k: pytest.fail("offline replay fetched the network"))
    replay = discover_t2_schedule_inventory(
        database, index_manifests, tmp_path / "unused", snapshot_manifest=result, offline=True,
        publication_evidence=publication_evidence,
    )
    assert [item["form_id"] for item in replay["schedules"]] == [item["form_id"] for item in result["schedules"]]
    assert replay["issues"] == result["issues"]
    assert replay["schedules"] == result["schedules"]
    index_paths = {}
    for language, manifest in index_manifests.items():
        index_path = tmp_path / f"index-{language}.json"
        index_path.write_text(json.dumps(manifest))
        index_paths[language] = index_path
    snapshot_path = tmp_path / "inventory.json"
    snapshot_path.write_text(json.dumps(result))
    completed = subprocess.run(
        [sys.executable, "-m", "cra_forms", "discover-t2-schedules",
         "--database", str(database), "--index-en", str(index_paths["en"]),
         "--index-fr", str(index_paths["fr"]), "--snapshot-manifest", str(snapshot_path),
         "--publication-evidence", str(publication_evidence_path),
         "--offline"], cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert completed.returncode == 0, completed.stderr
    assert json.loads(completed.stdout) == result

    full_snapshot_path = tmp_path / "full-index-inventory.json"
    full_snapshot_path.write_text(json.dumps(full_index_result))
    completed_full = subprocess.run(
        [sys.executable, "-m", "cra_forms", "discover-t2-schedules",
         "--database", str(database), "--index-en", str(index_paths["en"]),
         "--index-fr", str(index_paths["fr"]), "--snapshot-manifest", str(full_snapshot_path),
         "--publication-evidence", str(publication_evidence_path),
         "--all-indexed-schedules", "--offline"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert completed_full.returncode == 0, completed_full.stderr
    assert json.loads(completed_full.stdout) == full_index_result


def test_pinned_t2_schedule_inventory_reconciles_all_return_references():
    from jsonschema import Draft202012Validator

    evidence = ROOT / "specs/evidence"
    indexes = {
        language: json.loads((evidence / f"discovery-t2-schedule-index-{language}.json").read_text())
        for language in ("en", "fr")
    }
    inventory = json.loads((evidence / "discovery-t2-schedules.json").read_text())
    schema = json.loads((ROOT / "specs/schemas/t2-schedule-discovery.schema.json").read_text())
    validate_contract(schema, inventory)
    assert list(Draft202012Validator(schema).iter_errors(inventory)) == []
    expected_ids = {
        "T2SCH1", "T2SCH100", "T2SCH125", "T2SCH141", "T2SCH18", "T2SCH2", "T2SCH20",
        "T2SCH21", "T2SCH23", "T2SCH24", "T2SCH27", "T2SCH3", "T2SCH31", "T2SCH38",
        "T2SCH4", "T2SCH43", "T2SCH5", "T2SCH55", "T2SCH56", "T2SCH58", "T2SCH63",
        "T2SCH67", "T2SCH68", "T2SCH7", "T2SCH78", "T2SCH91", "T2SCH92", "T2SCH97",
    }
    assert inventory["contract_version"] == "1"
    assert inventory["operation"] == "discover_t2_schedule_inventory"
    assert {schedule["form_id"] for schedule in inventory["schedules"]} == expected_ids
    assert len(inventory["schedules"]) == 28
    assert inventory["status"] == "partial_review_required"
    assert all(set(schedule["source_references"]) == {"en", "fr"} for schedule in inventory["schedules"])
    assert all(
        reference["logic_status"] == "written_only"
        for schedule in inventory["schedules"]
        for references in schedule["source_references"].values()
        for reference in references
    )
    assert sum(
        details["status"] == "landing_page_discovered"
        for schedule in inventory["schedules"] for details in schedule["languages"].values()
    ) == 54
    absent = next(schedule for schedule in inventory["schedules"] if schedule["form_id"] == "T2SCH92")
    assert absent["status"] == "not_published_by_cra"
    assert all(result["status"] == "not_published_by_cra" for result in absent["languages"].values())
    publication_evidence = json.loads((evidence / "t2sch92-publication-evidence.json").read_text())
    assert absent["publication_evidence"]["fillable_pdf_available"] is False
    assert absent["publication_evidence"]["fields"] == []
    for language in ("en", "fr"):
        assert absent["languages"][language]["title_candidate"] == publication_evidence["localizations"][language]["title"]
        assert "Part XIII.1" in absent["languages"][language]["purpose_candidate"] or language == "fr"
        for role in ("availability_source", "calculation_source", "return_line_source"):
            source = publication_evidence["localizations"][language][role]
            assert hashlib.sha256((ROOT / source["artifact_path"]).read_bytes()).hexdigest() == source["sha256"]
            assert absent["publication_evidence"]["localizations"][language]["sources"][role]["sha256"] == source["sha256"]
    missing_purpose = {
        (issue["form_id"], issue["language"])
        for issue in inventory["issues"] if issue["code"] == "page_purpose_not_extracted"
    }
    assert missing_purpose == {
        (form_id, language)
        for form_id in ("T2SCH125", "T2SCH141", "T2SCH56", "T2SCH58", "T2SCH67", "T2SCH68", "T2SCH78")
        for language in ("en", "fr")
    }
    for language, index in indexes.items():
        seed = index["seed"]
        assert hashlib.sha256((ROOT / seed["artifact_path"]).read_bytes()).hexdigest() == seed["sha256"]
    for schedule in inventory["schedules"]:
        for details in schedule["languages"].values():
            discovery = details.get("landing_page")
            if discovery:
                seed = discovery["seed"]
                assert hashlib.sha256((ROOT / seed["artifact_path"]).read_bytes()).hexdigest() == seed["sha256"]


def test_pinned_t2_full_index_inventory_accounts_for_all_bilingual_schedule_pages():
    from jsonschema import Draft202012Validator

    evidence = ROOT / "specs/evidence"
    indexes = {
        language: json.loads((evidence / f"discovery-t2-schedule-index-{language}.json").read_text())
        for language in ("en", "fr")
    }
    return_inventory = json.loads((evidence / "discovery-t2-schedules.json").read_text())
    inventory = json.loads((evidence / "discovery-t2-all-indexed-schedules.json").read_text())
    schema = json.loads((ROOT / "specs/schemas/t2-schedule-discovery.schema.json").read_text())
    validate_contract(schema, inventory)

    indexed_ids = {}
    for language, index in indexes.items():
        indexed_ids[language] = {
            item["candidate_form_id"] for item in index["resources"]
            if item.get("candidate_form_id", "").startswith("T2SCH")
            and item["resource_kind"] == "form_landing_page_candidate"
        }
        assert len(indexed_ids[language]) == 139
    assert indexed_ids["en"] == indexed_ids["fr"]

    assert list(Draft202012Validator(schema).iter_errors(inventory)) == []
    by_id = {item["form_id"]: item for item in inventory["schedules"]}
    return_ids = {item["form_id"] for item in return_inventory["schedules"]}
    assert inventory["scope"] == "T2_return_references_and_bilingual_official_index_entries"
    assert len(by_id) == 140
    assert set(by_id) == indexed_ids["en"] | {"T2SCH92"}
    assert len(indexed_ids["en"] & return_ids) == 27
    assert sum(item["discovery_basis"] == "official_index_entry" for item in by_id.values()) == 112
    assert sum(item["discovery_basis"] == "t2_return_reference" for item in by_id.values()) == 28
    assert sum(issue["code"] == "page_purpose_not_extracted" for issue in inventory["issues"]) == 88

    page_count = 0
    fillable_page_count = 0
    for form_id in indexed_ids["en"]:
        item = by_id[form_id]
        assert item["status"] == "discovered"
        for language in ("en", "fr"):
            result = item["languages"][language]
            assert result["status"] == "landing_page_discovered"
            page = result["landing_page"]
            seed = page["seed"]
            snapshot = ROOT / seed["artifact_path"]
            assert hashlib.sha256(snapshot.read_bytes()).hexdigest() == seed["sha256"]
            assert seed["language"] == language and seed["form_id"] == form_id
            assert any(resource["resource_kind"] == "fillable_pdf_candidate"
                       for resource in page["resources"])
            page_count += 1
            fillable_page_count += 1
    assert page_count == fillable_page_count == 278

    indexed_only = indexed_ids["en"] - return_ids
    assert all(by_id[form_id]["discovery_basis"] == "official_index_entry"
               and by_id[form_id]["source_references"] == {} for form_id in indexed_only)
    absent = by_id["T2SCH92"]
    assert absent["status"] == "not_published_by_cra"
    assert absent["discovery_basis"] == "t2_return_reference"
