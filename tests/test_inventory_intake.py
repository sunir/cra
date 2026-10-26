"""Batch T2 schedule intake from the official bilingual schedule inventory."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
INVENTORY = ROOT / "specs/evidence/discovery-t2-schedules.json"


def test_t2_first_candidate_plan_is_bilingual_and_does_not_claim_applicability():
    from cra_forms.pipeline import t2_inventory_candidate_plan

    inventory = json.loads(INVENTORY.read_text(encoding="utf-8"))
    plan, report = t2_inventory_candidate_plan(inventory)
    assert report["selected"] > 0
    assert report["selected"] % 2 == 0
    for key, selection in plan["forms"].items():
        assert selection["role"] == "schedule"
        assert selection["applicability"] == "not_evaluated"
        assert selection["edition_identity_method"] == "first_official_fillable_resource_bilingual_filename_match"
        form_id, language = key.rsplit(":", 1)
        assert selection["source_url"].endswith(f"{language[0]}.pdf")
        assert selection["edition"].startswith(f"{form_id}-CRA-")


def test_t2_first_candidate_plan_excludes_unpublished_and_mismatched_pairs():
    from cra_forms.pipeline import t2_inventory_candidate_plan

    def page(form_id, language, filename):
        return {"seed": {"form_id": form_id, "family": "T2", "language": language},
                "resources": ([{"resource_kind": "fillable_pdf_candidate", "url": f"https://cra.test/{filename}"}]
                              if filename else [])}

    inventory = {"operation": "discover_t2_schedule_inventory", "schedules": [
        {"form_id": "T2SCH1", "languages": {
            "en": {"landing_page": page("T2SCH1", "en", "s1-fill-25e.pdf")},
            "fr": {"landing_page": page("T2SCH1", "fr", "s1-fill-25f.pdf")}}},
        {"form_id": "T2SCH2", "languages": {
            "en": {"landing_page": page("T2SCH2", "en", "s2-fill-25e.pdf")},
            "fr": {"landing_page": page("T2SCH2", "fr", "s2-fill-24f.pdf")}}},
        {"form_id": "T2SCH3", "languages": {
            "en": {"status": "not_published_by_cra"},
            "fr": {"status": "not_published_by_cra"}}},
    ]}
    plan, report = t2_inventory_candidate_plan(inventory)
    assert set(plan["forms"]) == {"T2SCH1:en", "T2SCH1:fr"}
    assert sum(item["status"] == "bilingual_filename_mismatch" for item in report["excluded"]) == 2
    assert sum(item["status"] == "no_fillable_candidate" for item in report["excluded"]) == 2


def test_all_indexed_t2_candidate_plan_resolves_pinned_and_new_bilingual_artifacts():
    from cra_forms.pipeline import t2_inventory_candidate_plan

    inventory = json.loads((ROOT / "specs/evidence/discovery-t2-all-indexed-schedules.json").read_text(encoding="utf-8"))
    plan, report = t2_inventory_candidate_plan(inventory, ROOT / "data/sources/t2-schedules")
    assert len(plan["forms"]) == 218
    assert sum(item["status"] == "candidate_selected_review_required" for item in report["resolutions"]) == 218
    assert sum(item["status"] == "exact_pinned_match" for item in report["resolutions"]) == 60
    assert sum(item["status"] == "no_fillable_candidate" for item in report["resolutions"]) == 2
    for form_id in {key.rsplit(":", 1)[0] for key in plan["forms"]}:
        assert {key.rsplit(":", 1)[1] for key in plan["forms"] if key.startswith(f"{form_id}:")} == {"en", "fr"}


@pytest.mark.skipif(
    os.environ.get("CRA_T2_INVENTORY_INGEST") != "1",
    reason="set CRA_T2_INVENTORY_INGEST=1 to replay all 54 bilingual schedule PDFs",
)
def test_ingest_all_published_t2_schedules_from_inventory(tmp_path):
    inventory = json.loads(INVENTORY.read_text(encoding="utf-8"))
    inventory_path = tmp_path / "inventory.json"
    inventory_path.write_text(json.dumps(inventory), encoding="utf-8")
    database = tmp_path / "t2-schedules.sqlite"
    env = os.environ.copy()
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        env.pop(key, None)

    completed = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest-t2-inventory",
         "--inventory", str(inventory_path), "--manifest-root", str(ROOT / "data/sources"),
         "--source-root", str(tmp_path / "sources"), "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False, env=env,
    )
    assert completed.returncode == 0, completed.stderr
    result = json.loads(completed.stdout)
    assert result["operation"] == "ingest_t2_schedule_inventory"
    assert result["prepared_count"] == result["ingest_tree"]["artifact_count"] == 54
    assert result["edition_plan_resolution"]["selected"] == 54
    assert any(
        item["form_id"] == "T2SCH92" and item["status"] == "no_landing_page"
        for item in result["edition_plan_resolution"]["excluded"]
    )
    assert result["ingest_tree"]["integrity_check"] == "ok"
    assert result["ingest_tree"]["foreign_key_violations"] == 0
    assert result["ingest_tree"]["document_coverage_included"] is False
    expected = {
        (item["form_id"], item["language"])
        for item in result["edition_plan_resolution"]["resolutions"]
        if item["status"] == "exact_pinned_match"
    }
    assert {(item["form_id"], item["language"]) for item in result["documents"]} == expected
    reports = result["ingest_tree"]["document_reports"]
    assert {(item["form_id"], item["language"]) for item in reports} == expected
    assert all(item["capabilities"]["read"]["status"] for item in reports)
    assert all(item["capabilities"]["fill"]["status"] for item in reports)
    assert all(item["structure"]["semantic_fields"] > 0 for item in reports)
    for item in reports:
        assert item["coverage"]["status"] == "not_computed"
        assert item["review_queue"]["status"] == "available_from_report"
