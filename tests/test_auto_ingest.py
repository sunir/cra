"""The page-to-SQLite intake path runs deterministically without hand-authored manifests."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

from cra_forms.catalog import describe_form
from cra_forms.pipeline import ingest_discovery_crawl
from cra_forms.runtime import fill_form, read_form

ROOT = Path(__file__).parents[1]
DISCOVERY = ROOT / "data/sources/t2short/t2short-discovery-19e.json"
PDF = ROOT / "data/sources/t2short/t2short-fill-19e.pdf"
MANIFEST = json.loads(PDF.with_suffix(".manifest.json").read_text(encoding="utf-8"))
FR_PDF = ROOT / "data/sources/t2short/t2short-fill-19f.pdf"
FR_MANIFEST = json.loads(FR_PDF.with_suffix(".manifest.json").read_text(encoding="utf-8"))


def test_ingest_page_builds_manifest_catalog_and_roundtrips_without_llm(tmp_path):
    database = tmp_path / "automatic.sqlite"
    generated_manifest = tmp_path / "T2SHORT-2019-en.manifest.json"
    env = os.environ.copy()
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        env.pop(key, None)

    args = [
        sys.executable, "-m", "cra_forms", "ingest-page",
        "--discovery-page", str(DISCOVERY), "--role", "return", "--edition", MANIFEST["edition"],
        "--source-url", MANIFEST["source_url"], "--pdf", str(PDF),
        "--manifest-output", str(generated_manifest), "--database", str(database),
    ]
    ambiguous = subprocess.run(
        args[:args.index("--source-url")] + args[args.index("--source-url") + 2:],
        cwd=ROOT, capture_output=True, text=True, check=False, env=env,
    )
    assert ambiguous.returncode == 2
    error = json.loads(ambiguous.stderr)
    assert error["error"]["code"] == "INVALID_INPUT"
    assert "select --source-url explicitly" in error["error"]["message"]

    completed = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, check=False, env=env)
    assert completed.returncode == 0, completed.stderr
    result = json.loads(completed.stdout)
    assert result["operation"] == "ingest_discovered_page"
    assert result["ingest"]["status"] == "catalogued_review_required"
    assert result["manifest"]["sha256"] == hashlib.sha256(PDF.read_bytes()).hexdigest()
    assert generated_manifest.is_file()
    assert json.loads(generated_manifest.read_text(encoding="utf-8")) == result["manifest"]

    contract = describe_form(database, "T2SHORT", "en", MANIFEST["edition"])
    assert len(contract["semantic_fields"]) == 129
    field_id = f"T2SHORT:{MANIFEST['edition']}:line:002:0:text"
    complete_read = read_form(PDF, database)
    assert {item["field_id"] for item in complete_read["fields"]} == {
        item["field_id"] for item in contract["semantic_fields"]
    }
    assert len(complete_read["fields"]) == 129
    blank = read_form(PDF, database, field_ids=[field_id])
    assert blank["document"]["sha256"] == hashlib.sha256(PDF.read_bytes()).hexdigest()
    assert next(item for item in blank["fields"] if item["field_id"] == field_id)["value_status"] == "blank"

    output = tmp_path / "automatic-filled.pdf"
    filled = fill_form(
        PDF, {field_id: "Example Corporation"}, output, database,
        "T2SHORT", MANIFEST["edition"], "en",
    )
    assert filled["readback"] == {field_id: "Example Corporation"}
    observed = read_form(output, database, field_ids=[field_id])
    assert next(item for item in observed["fields"] if item["field_id"] == field_id)["value"] == "Example Corporation"

    package_request_path = tmp_path / "package-fill-request.json"
    package_output = tmp_path / "package-filled.pdf"
    package_request_path.write_text(json.dumps({
        "form_id": "T2SHORT", "edition_id": MANIFEST["edition"], "language": "en",
        "template": str(PDF), "output": str(package_output),
        "artifact_sha256": hashlib.sha256(PDF.read_bytes()).hexdigest(),
        "context": {"fiscal_period_start": "2019-01-01", "fiscal_period_end": "2019-12-31"},
        "values": {field_id: "Package Pipeline Corporation"},
    }), encoding="utf-8")
    package_fill = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-package", "--request",
         str(package_request_path), "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=True, env=env,
    )
    package_report = json.loads(package_fill.stdout)
    package_schema = json.loads(
        (ROOT / "cra_forms/schemas/package-fill-result.schema.json").read_text(encoding="utf-8")
    )
    Draft202012Validator.check_schema(package_schema)
    Draft202012Validator(package_schema).validate(package_report)
    assert package_report["status"] == "partial_package_filled"
    assert package_report["generated_documents"][0]["form_id"] == "T2SHORT"
    assert package_report["generated_documents"][0]["readback"] == {
        field_id: "Package Pipeline Corporation",
    }
    assert package_output.is_file()
    package_observed = read_form(package_output, database, field_ids=[field_id])
    assert package_observed["fields"][0]["value"] == "Package Pipeline Corporation"


def test_ingest_crawl_batches_explicit_bilingual_return_editions(tmp_path):
    crawl = {
        "contract_version": "1",
        "operation": "discover_crawl",
        "pages": [
            {"discovery": json.loads(DISCOVERY.read_text(encoding="utf-8"))},
            {"discovery": json.loads((ROOT / "data/sources/t2short/t2short-discovery-19f.json").read_text(encoding="utf-8"))},
        ],
    }
    crawl_path = tmp_path / "crawl.json"
    crawl_path.write_text(json.dumps(crawl), encoding="utf-8")
    selection = {
        "forms": {
            "T2SHORT:en": {
                "edition": MANIFEST["edition"], "role": "return",
                "source_url": MANIFEST["source_url"], "pdf_path": str(PDF),
            },
            "T2SHORT:fr": {
                "edition": FR_MANIFEST["edition"], "role": "return",
                "source_url": FR_MANIFEST["source_url"], "pdf_path": str(FR_PDF),
            },
        },
    }
    selection_path = tmp_path / "selection.json"
    selection_path.write_text(json.dumps(selection), encoding="utf-8")
    database = tmp_path / "bilingual.sqlite"
    source_root = tmp_path / "source"
    env = os.environ.copy()
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        env.pop(key, None)

    ambiguous_selection = json.loads(json.dumps(selection))
    ambiguous_selection["forms"]["T2SHORT:en"].pop("source_url")
    ambiguous_path = tmp_path / "ambiguous-selection.json"
    ambiguous_path.write_text(json.dumps(ambiguous_selection), encoding="utf-8")
    ambiguous = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest-crawl",
         "--crawl", str(crawl_path), "--selection", str(ambiguous_path),
         "--source-root", str(tmp_path / "ambiguous-source"),
         "--database", str(tmp_path / "ambiguous.sqlite")],
        cwd=ROOT, capture_output=True, text=True, check=False, env=env,
    )
    assert ambiguous.returncode == 2
    assert "specify source_url explicitly" in json.loads(ambiguous.stderr)["error"]["message"]

    completed = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest-crawl",
         "--crawl", str(crawl_path), "--selection", str(selection_path),
         "--source-root", str(source_root), "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False, env=env,
    )
    assert completed.returncode == 0, completed.stderr
    result = json.loads(completed.stdout)
    assert result["operation"] == "ingest_discovery_crawl"
    assert result["prepared_count"] == 2
    assert result["ingest_tree"]["artifact_count"] == 2
    assert result["ingest_tree"]["integrity_check"] == "ok"
    assert {(item["form_id"], item["language"]) for item in result["documents"]} == {
        ("T2SHORT", "en"), ("T2SHORT", "fr"),
    }
    for language, edition in (("en", MANIFEST["edition"]), ("fr", FR_MANIFEST["edition"])):
        contract = describe_form(database, "T2SHORT", language, edition)
        assert len(contract["semantic_fields"]) == 129


def test_discovery_batch_keeps_successful_downloads_when_another_url_fails(tmp_path, monkeypatch):
    pages = [
        json.loads(DISCOVERY.read_text(encoding="utf-8")),
        json.loads((ROOT / "data/sources/t2short/t2short-discovery-19f.json").read_text(encoding="utf-8")),
    ]
    crawl = {"operation": "discover_crawl", "pages": [{"discovery": page} for page in pages]}
    selections = {"forms": {
        "T2SHORT:en": {"edition": MANIFEST["edition"], "role": "return", "source_url": MANIFEST["source_url"]},
        "T2SHORT:fr": {"edition": FR_MANIFEST["edition"], "role": "return", "source_url": FR_MANIFEST["source_url"]},
    }}

    def fetch(url, artifact_dir):
        if url == MANIFEST["source_url"]:
            raise ValueError("temporary source timeout")
        digest = hashlib.sha256(FR_PDF.read_bytes()).hexdigest()
        cached = tmp_path / "cached-fr.pdf"
        cached.write_bytes(FR_PDF.read_bytes())
        return cached, digest

    monkeypatch.setattr("cra_forms.pipeline.fetch_pdf", fetch)
    result = ingest_discovery_crawl(crawl, selections, tmp_path / "source", tmp_path / "partial.sqlite",
                                    tmp_path / "artifacts")
    assert result["status"] == "catalogued_review_required"
    assert result["prepared_count"] == 1
    assert result["download_failures"] == [{
        "form_id": "T2SHORT", "language": "en", "source_url": MANIFEST["source_url"],
        "status": "fetch_failed", "error": "temporary source timeout",
    }]
    assert result["ingest_tree"]["artifact_count"] == 1


def test_ingest_package_uses_sourced_linked_form_and_explicit_edition_plan(tmp_path):
    page = json.loads(DISCOVERY.read_text(encoding="utf-8"))
    seed = page["seed"]
    package_url = "https://www.canada.ca/en/revenue-agency/services/forms-publications/tax-packages-years/test-package.html"
    root_page = json.loads(json.dumps(page))
    root_page["seed"].update({
        "form_id": "T2-PACKAGE-TEST", "seed_kind": "package_landing_page", "url": package_url,
    })
    candidates = [
        {key: resource.get(key) for key in ("url", "link_text", "section_heading", "resource_kind", "review_status")}
        for resource in page["resources"]
        if resource.get("resource_kind") == "fillable_pdf_candidate"
    ]
    crawl = {
        "operation": "discover_crawl",
        "pages": [
            {"depth": 0, "discovery": root_page},
            {"depth": 1, "parent_url": package_url, "discovery": page},
        ],
        "edges": [{
            "source_url": package_url, "target_url": seed["url"],
            "candidate_form_id": "T2SHORT", "link_text": "T2 Short Return",
        }],
    }
    package = {
        "operation": "package",
        "primary_return": {
            "form": {"form_id": "T2", "family": "T2"},
            "edition_id": "T2-current", "language": "en",
        },
        "discovered_package_forms": [{
            "target_form_id_candidate": "T2SHORT", "landing_url": seed["url"],
            "fillable_pdf_candidates": candidates,
            "source_evidence": {"source_url": package_url, "source_sha256": root_page["seed"]["sha256"]},
        }],
    }
    plan = {
        "forms": {
            "T2SHORT": {
                "edition": MANIFEST["edition"], "role": "supporting_input",
                "source_url": MANIFEST["source_url"], "pdf_path": str(PDF),
            },
        },
    }
    crawl_path = tmp_path / "crawl.json"
    package_path = tmp_path / "package.json"
    plan_path = tmp_path / "edition-plan.json"
    crawl_path.write_text(json.dumps(crawl), encoding="utf-8")
    package_path.write_text(json.dumps(package), encoding="utf-8")
    plan_path.write_text(json.dumps(plan), encoding="utf-8")
    database = tmp_path / "package.sqlite"
    mismatched_package = json.loads(json.dumps(package))
    mismatched_package["discovered_package_forms"][0]["source_evidence"]["source_sha256"] = "0" * 64
    mismatched_path = tmp_path / "mismatched-package.json"
    mismatched_path.write_text(json.dumps(mismatched_package), encoding="utf-8")
    rejected = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest-package",
         "--crawl", str(crawl_path), "--package", str(mismatched_path),
         "--edition-plan", str(plan_path), "--source-root", str(tmp_path / "rejected-source"),
         "--database", str(tmp_path / "rejected.sqlite")],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert rejected.returncode == 2
    assert "not sourced to this crawl's root page" in json.loads(rejected.stderr)["error"]["message"]

    completed = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest-package",
         "--crawl", str(crawl_path), "--package", str(package_path),
         "--edition-plan", str(plan_path), "--source-root", str(tmp_path / "source"),
         "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert completed.returncode == 0, completed.stderr
    result = json.loads(completed.stdout)
    assert result["operation"] == "ingest_package_crawl"
    assert result["package_return"] == {
        "form_id": "T2", "edition_id": "T2-current", "language": "en",
    }
    assert result["prepared_count"] == 1
    assert result["documents"][0]["form_id"] == "T2SHORT"
    assert result["documents"][0]["source_url"] == MANIFEST["source_url"]
    assert len(describe_form(database, "T2SHORT", "en", MANIFEST["edition"])["semantic_fields"]) == 129


def test_ingest_tree_can_include_detailed_document_coverage_on_request(tmp_path):
    source_root = tmp_path / "source"
    source_root.mkdir()
    shutil.copyfile(PDF, source_root / "t2short.pdf")
    shutil.copyfile(PDF.with_suffix(".manifest.json"), source_root / "t2short.manifest.json")
    database = tmp_path / "detailed.sqlite"
    completed = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest-tree", "--root", str(source_root),
         "--database", str(database), "--include-document-coverage"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert completed.returncode == 0, completed.stderr
    result = json.loads(completed.stdout)
    assert result["document_coverage_included"] is True
    assert len(result["document_reports"]) == 1
    report = result["document_reports"][0]
    assert report["structure"]["semantic_fields"] == 129
    assert report["capabilities"]["read"]["status"] == "supported"
    assert report["capabilities"]["fill"]["status"] == "supported"
    assert report["coverage"]["counts"]["widgets"] == 154
    assert report["coverage"]["counts"]["normalized_widgets"] == 149
    assert report["review_queue"]["unmapped_pdf_fields"]["count"] == 5
    assert report["review_queue"]["unresolved_xfa_fields"]["count"] == 2
