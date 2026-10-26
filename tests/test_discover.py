"""Story: official landing pages create provenance-backed discovery candidates."""

import hashlib
import json
from collections import Counter
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import ValidationError

from cra_forms import discover as discover_module
from cra_forms.discover import (
    crawl_landing_pages, extract_landing_page, manifest_from_discovery_page,
    manifest_from_t2_schedule_inventory,
)
from cra_forms.schema_validation import validate_contract


ROOT = Path(__file__).parents[1]
SEED = "https://www.canada.ca/en/revenue-agency/services/forms-publications/tax-packages-years/general-income-tax-benefit-package/ontario.html"

HTML = """<!doctype html><html><head>
<meta name="description" content="The tax package includes the federal tax return and forms that may apply.">
</head><body><nav><a href="/en/revenue-agency.html">CRA home</a></nav>
<main id="wb-cont"><h1>Ontario - 2025 Income tax package</h1>
<p>Use this package for the province where you lived.</p>
<h2>Download or view your return and provincial forms</h2><h3>Federal tax</h3>
<a href="/content/dam/cra-arc/formspubs/pbg/5000-r/5000-r-fill-25e.pdf">2025 Accessible Fillable PDF</a>
<a href="https://get.adobe.com/reader/">Acrobat Reader</a>
<h3>Ontario tax</h3>
<p>If you received income outside Ontario, use <a href="/en/revenue-agency/services/forms-publications/forms/on428.html">Form ON428 - Ontario Tax</a> instead of the provincial worksheet.</p>
<h2>Information and worksheets</h2>
<a href="/en/revenue-agency/services/forms-publications/publications/t1-general.html">Federal income tax guide</a>
<a href="/content/dam/cra-arc/formspubs/pbg/5000-r/5000-r-25e.pdf">Standard print PDF</a>
</main><footer><a href="/en.html">Canada.ca</a></footer>
</body></html>"""


def test_discovery_extracts_bilingual_page_metadata_and_resource_candidates():
    result = extract_landing_page(
        HTML, SEED, form_id="T1-PACKAGE-ON-2025", family="T1", language="en",
        seed_kind="package_landing_page", artifact_path="snapshot.html", acquired_at="2026-10-08",
    )
    assert result["operation"] == "discover"
    assert result["scope"] == "one_official_landing_page"
    assert result["page_metadata"] == {
        "title_candidate": "Ontario - 2025 Income tax package",
        "purpose_candidate": "The tax package includes the federal tax return and forms that may apply.",
        "metadata_status": "source_text_candidate",
    }
    resources = {item["link_text"]: item for item in result["resources"]}
    assert len(resources) == 4
    assert resources["2025 Accessible Fillable PDF"]["resource_kind"] == "fillable_pdf_candidate"
    assert resources["2025 Accessible Fillable PDF"]["url"].endswith("5000-r-fill-25e.pdf")
    assert resources["Form ON428 - Ontario Tax"]["resource_kind"] == "form_landing_page_candidate"
    assert "If you received income outside Ontario" in resources["Form ON428 - Ontario Tax"]["link_context"]
    assert resources["Federal income tax guide"]["resource_kind"] == "guide_or_worksheet_candidate"
    assert resources["Standard print PDF"]["resource_kind"] == "standard_print_pdf_candidate"
    assert all(item["review_status"] == "discovery_candidate" for item in resources.values())


def test_discovery_rejects_non_cra_seed_before_fetch():
    with pytest.raises(ValueError, match="official HTTPS CRA URL"):
        extract_landing_page(HTML, "https://example.org/page.html", form_id="T2", family="T2", language="en")


def test_discovery_does_not_mistake_download_boilerplate_for_purpose():
    page = "https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch125.html"
    html = "<main><h1>T2SCH125 Income Statement Information</h1><p>This form is also available for the years listed below:</p></main>"
    result = extract_landing_page(html, page, form_id="T2SCH125", family="T2", language="en")
    assert result["page_metadata"]["purpose_candidate"] is None
    assert "page_purpose_not_extracted" in result["issues"]
    french = extract_landing_page(
        "<main><h1>T2SCH125</h1><p>Ce formulaire est également disponible pour les années suivantes :</p></main>",
        "https://www.canada.ca/fr/agence-revenu/services/formulaires-publications/formulaires/t2sch125.html",
        form_id="T2SCH125", family="T2", language="fr",
    )
    assert french["page_metadata"]["purpose_candidate"] is None


def test_discovery_classifies_french_pdf_variants():
    page = "https://www.canada.ca/fr/agence-revenu/services/formulaires-publications/formulaires/t2.html"
    html = """<html><body><h1>T2</h1><h2>Façons d'obtenir le formulaire</h2>
    <a href="/a-fill.pdf">PDF à remplir accessibles</a>
    <a href="/a-print.pdf">PDF en caractères standards</a>
    <a href="/a-large.pdf">PDF en gros caractères</a>
    <a href="/a.txt">Texte électronique</a></body></html>"""
    result = extract_landing_page(html, page, form_id="T2", family="T2", language="fr")
    kinds = {item["link_text"]: item["resource_kind"] for item in result["resources"]}
    assert kinds == {
        "PDF à remplir accessibles": "fillable_pdf_candidate",
        "PDF en caractères standards": "standard_print_pdf_candidate",
        "PDF en gros caractères": "large_print_pdf_candidate",
        "Texte électronique": "accessible_text_candidate",
    }


def test_discover_cli_replays_hash_pinned_html_snapshot(tmp_path):
    html_path = tmp_path / "ontario.html"
    html_path.write_text(HTML, encoding="utf-8")
    digest = hashlib.sha256(html_path.read_bytes()).hexdigest()
    output = tmp_path / "inventory.json"
    completed = subprocess.run(
        [sys.executable, "-m", "cra_forms", "discover", "--url", SEED,
         "--form-id", "T1-PACKAGE-ON-2025", "--family", "T1", "--language", "en",
         "--seed-kind", "package_landing_page", "--html", str(html_path),
         "--sha256", digest, "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert completed.returncode == 0, completed.stderr
    result = json.loads(completed.stdout)
    discovery_schema = json.loads(
        (ROOT / "cra_forms/schemas/discovery-page-result.schema.json").read_text()
    )
    validate_contract(discovery_schema, result)
    assert result["seed"]["sha256"] == digest
    assert result["seed"]["byte_size"] == html_path.stat().st_size
    assert json.loads(output.read_text(encoding="utf-8")) == result

    malformed = json.loads(json.dumps(result))
    malformed["resources"][0]["url"] = "https://["
    with pytest.raises(ValidationError):
        validate_contract(discovery_schema, malformed)

    mismatch = subprocess.run(
        [sys.executable, "-m", "cra_forms", "discover", "--url", SEED,
         "--form-id", "T1-PACKAGE-ON-2025", "--family", "T1", "--language", "en",
         "--html", str(html_path), "--sha256", "0" * 64],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert mismatch.returncode == 2
    assert json.loads(mismatch.stderr)["error"]["code"] == "INVALID_INPUT"


def test_manifest_cli_validates_discovery_contract_before_writing(tmp_path):
    discovery_path = ROOT / "specs/evidence/discovery-5000-r-2025-en.json"
    discovery = json.loads(discovery_path.read_text(encoding="utf-8"))
    source_url = next(
        item["url"] for item in discovery["resources"]
        if item["resource_kind"] == "fillable_pdf_candidate"
        and item["url"].endswith("5000-r-fill-25e.pdf")
    )
    output = tmp_path / "generated.manifest.json"
    args = [
        sys.executable, "-m", "cra_forms", "manifest-from-discovery",
        "--discovery-page", str(discovery_path), "--role", "return",
        "--edition", "5000-R-2025-select-provinces", "--source-url", source_url,
        "--output", str(output),
    ]
    generated = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, check=False)
    assert generated.returncode == 0, generated.stderr
    manifest = json.loads(generated.stdout)
    assert manifest["source_url"] == source_url
    assert manifest["form_id"] == "5000-R"
    assert json.loads(output.read_text(encoding="utf-8")) == manifest

    malformed = json.loads(json.dumps(discovery))
    malformed["resources"][0]["url"] = "https://["
    malformed_path = tmp_path / "malformed-discovery.json"
    malformed_path.write_text(json.dumps(malformed), encoding="utf-8")
    rejected_output = tmp_path / "rejected.manifest.json"
    rejected = subprocess.run(
        [
            sys.executable, "-m", "cra_forms", "manifest-from-discovery",
            "--discovery-page", str(malformed_path), "--role", "return",
            "--edition", "5000-R-2025-select-provinces", "--source-url", source_url,
            "--output", str(rejected_output),
        ],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert rejected.returncode == 2
    assert json.loads(rejected.stderr)["error"]["code"] == "INVALID_INPUT"
    assert not rejected_output.exists()


def test_pinned_live_t1_t2_discovery_snapshots_replay_bilingually():
    evidence_dir = ROOT / "specs/evidence"
    expected_counts = {
        "discovery-t1-on-en.json": {
            "form_landing_page_candidate": 23, "package_page_candidate": 3,
            "related_official_page_candidate": 2,
        },
        "discovery-t1-on-fr.json": {
            "form_landing_page_candidate": 23, "package_page_candidate": 3,
            "related_official_page_candidate": 2,
        },
        "discovery-t1-ontario-return-en.json": {
            "package_page_candidate": 1, "form_landing_page_candidate": 1,
            "fillable_pdf_candidate": 1, "standard_print_pdf_candidate": 1,
            "large_print_pdf_candidate": 1, "accessible_text_candidate": 1,
            "related_official_page_candidate": 1,
        },
        "discovery-t1-ontario-return-fr.json": {
            "package_page_candidate": 1, "form_landing_page_candidate": 1,
            "fillable_pdf_candidate": 1, "standard_print_pdf_candidate": 1,
            "large_print_pdf_candidate": 1, "accessible_text_candidate": 1,
            "related_official_page_candidate": 1,
        },
        "discovery-t2-en.json": {
            "fillable_pdf_candidate": 15, "standard_print_pdf_candidate": 38,
            "large_print_pdf_candidate": 1, "form_landing_page_candidate": 1,
            "related_official_page_candidate": 1,
        },
        "discovery-t2-fr.json": {
            "fillable_pdf_candidate": 15, "standard_print_pdf_candidate": 41,
            "large_print_pdf_candidate": 1, "form_landing_page_candidate": 1,
            "related_official_page_candidate": 1,
        },
    }
    for filename, expected in expected_counts.items():
        recorded = json.loads((evidence_dir / filename).read_text(encoding="utf-8"))
        discovery_schema = json.loads(
            (ROOT / "cra_forms/schemas/discovery-page-result.schema.json").read_text()
        )
        validate_contract(discovery_schema, recorded)
        seed = recorded["seed"]
        snapshot = ROOT / seed["artifact_path"]
        raw = snapshot.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == seed["sha256"]
        replayed = extract_landing_page(
            raw.decode("utf-8", errors="replace"), seed["url"],
            form_id=seed["form_id"], family=seed["family"], language=seed["language"],
            seed_kind=seed["seed_kind"], artifact_path=seed["artifact_path"],
            acquired_at=seed["acquired_at"],
        )
        validate_contract(discovery_schema, replayed)
        counts = Counter(item["resource_kind"] for item in replayed["resources"])
        assert dict(counts) == expected
        assert replayed["page_metadata"] == recorded["page_metadata"]


def test_pinned_t1_package_crawls_validate_as_sourced_crawl_contracts():
    crawl_schema = json.loads(
        (ROOT / "cra_forms/schemas/discovery-crawl-result.schema.json").read_text()
    )
    crawl_paths = sorted((ROOT / "specs/evidence").glob("discovery-t1-*-crawl-*.json"))
    national_path = ROOT / "specs/evidence/discovery-t1-national-2025-en.json"
    crawl_paths.append(national_path)
    assert len(crawl_paths) == 7
    for path in crawl_paths:
        crawl = json.loads(path.read_text(encoding="utf-8"))
        validate_contract(crawl_schema, crawl)
        assert crawl["pages"]
        assert all(page["discovery"]["seed"]["sha256"] for page in crawl["pages"])
    national = json.loads(national_path.read_text(encoding="utf-8"))
    assert len(national["edges"]) == 284


def test_t2_schedule_manifest_uses_selected_official_pdf_and_snapshot_evidence(tmp_path):
    inventory_path = ROOT / "specs/evidence/discovery-t2-schedules.json"
    inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
    schedule = next(item for item in inventory["schedules"] if item["form_id"] == "T2SCH3")
    for language, suffix in (("en", "25e"), ("fr", "25f")):
        page = schedule["languages"][language]["landing_page"]
        pdf_url = next(
            item["url"] for item in page["resources"]
            if item["resource_kind"] == "fillable_pdf_candidate"
            and item["url"].endswith(f"t2sch3-fill-{suffix}.pdf")
        )
        manifest = manifest_from_t2_schedule_inventory(
            inventory, "T2SCH3", language, "T2SCH3-2025-fillable", pdf_url,
        )
        assert manifest["source_url"] == pdf_url
        assert manifest["landing_url"] == page["seed"]["url"]
        assert manifest["language"] == language
        assert manifest["title"] == page["page_metadata"]["title_candidate"]
        assert manifest["purpose"] == page["page_metadata"]["purpose_candidate"]
        assert manifest["resource_link_text"]
        assert [item["metadata_key"] for item in manifest["localization_sources"]] == ["title", "purpose"]
        assert all(item["source_sha256"] == page["seed"]["sha256"] for item in manifest["localization_sources"])

    page = schedule["languages"]["en"]["landing_page"]
    with pytest.raises(ValueError, match="exactly one official fillable or standard-print PDF candidate"):
        manifest_from_t2_schedule_inventory(
            inventory, "T2SCH3", "en", "T2SCH3-2025-fillable",
            "https://www.canada.ca/content/dam/cra-arc/forms/unknown.pdf",
        )
    stale_inventory = json.loads(json.dumps(inventory))
    stale_page = next(item for item in stale_inventory["schedules"] if item["form_id"] == "T2SCH3")["languages"]["en"]["landing_page"]
    stale_page["seed"]["sha256"] = "0" * 64
    pdf_url = next(
        item["url"] for item in page["resources"]
        if item["resource_kind"] == "fillable_pdf_candidate" and item["url"].endswith("t2sch3-fill-25e.pdf")
    )
    with pytest.raises(ValueError, match="snapshot hash mismatch"):
        manifest_from_t2_schedule_inventory(
            stale_inventory, "T2SCH3", "en", "T2SCH3-2025-fillable", pdf_url,
        )


def test_t2_schedule_manifest_preserves_missing_purpose_as_unresolved():
    inventory = json.loads((ROOT / "specs/evidence/discovery-t2-schedules.json").read_text())
    schedule = next(item for item in inventory["schedules"] if item["form_id"] == "T2SCH78")
    manifests = []
    for language, suffix in (("en", "e"), ("fr", "f")):
        page = schedule["languages"][language]["landing_page"]
        pdf_url = next(
            item["url"] for item in page["resources"]
            if item["resource_kind"] == "fillable_pdf_candidate"
            and item["url"].endswith(f"t2sch78-fill-25{suffix}.pdf")
        )
        manifest = manifest_from_t2_schedule_inventory(
            inventory, "T2SCH78", language, "T2SCH78-2025-fillable", pdf_url,
        )
        manifests.append(manifest)
        assert manifest["title"] == page["page_metadata"]["title_candidate"]
        assert manifest["purpose"] == ""
        assert manifest["purpose_status"] == "unresolved"
        assert [item["metadata_key"] for item in manifest["localization_sources"]] == ["title"]
    assert all(manifest["purpose_status"] == "unresolved" for manifest in manifests)


def test_t2_schedule_manifest_cli_feeds_manifest_into_ingest(tmp_path):
    inventory_path = ROOT / "specs/evidence/discovery-t2-schedules.json"
    inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
    schedule = next(item for item in inventory["schedules"] if item["form_id"] == "T2SCH3")
    page = schedule["languages"]["en"]["landing_page"]
    pdf_url = next(
        item["url"] for item in page["resources"]
        if item["resource_kind"] == "fillable_pdf_candidate" and item["url"].endswith("t2sch3-fill-25e.pdf")
    )
    manifest_path = tmp_path / "T2SCH3-en.manifest.json"
    completed = subprocess.run(
        [
            sys.executable, "-m", "cra_forms", "manifest-t2-schedule",
            "--inventory", str(inventory_path), "--form", "T2SCH3", "--language", "en",
            "--edition", "T2SCH3-2025-fillable", "--source-url", pdf_url,
            "--output", str(manifest_path),
        ],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert completed.returncode == 0, completed.stderr
    manifest = json.loads(completed.stdout)
    assert json.loads(manifest_path.read_text(encoding="utf-8")) == manifest

    database = tmp_path / "catalog.sqlite"
    pdf = ROOT / "data/sources/t2-schedules/t2sch3-fill-25e.pdf"
    ingested = subprocess.run(
        [
            sys.executable, "-m", "cra_forms", "ingest", "--manifest", str(manifest_path),
            "--pdf", str(pdf), "--database", str(database),
        ],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert ingested.returncode == 0, ingested.stderr
    result = json.loads(ingested.stdout)
    assert result["operation"] == "ingest"
    assert result["sha256"] == json.loads(pdf.with_suffix(".manifest.json").read_text())["sha256"]


def test_t1_return_manifests_derive_bilingually_and_feed_ingestion(tmp_path):
    for language, suffix in (("en", "25e"), ("fr", "25f")):
        discovery_path = ROOT / f"specs/evidence/discovery-t1-ontario-return-{language}.json"
        discovery = json.loads(discovery_path.read_text(encoding="utf-8"))
        pdf_url = next(
            item["url"] for item in discovery["resources"]
            if item["resource_kind"] == "fillable_pdf_candidate"
            and item["url"].endswith(f"5006-r-fill-{suffix}.pdf")
        )
        manifest = manifest_from_discovery_page(
            discovery, "return", "5006-R-2025-Ontario", pdf_url,
        )
        assert manifest["form_id"] == "5006-R"
        assert manifest["family"] == "T1"
        assert manifest["role"] == "return"
        assert manifest["language"] == language
        assert manifest["source_url"] == pdf_url
        assert manifest["localization_sources"][0]["source_sha256"] == discovery["seed"]["sha256"]

    crawl_path = ROOT / "specs/evidence/discovery-t1-on-crawl-en.json"
    discovery_path = ROOT / "specs/evidence/discovery-t1-ontario-return-en.json"
    discovery = json.loads(discovery_path.read_text(encoding="utf-8"))
    pdf_url = next(
        item["url"] for item in discovery["resources"]
        if item["resource_kind"] == "fillable_pdf_candidate"
        and item["url"].endswith("5006-r-fill-25e.pdf")
    )
    manifest_path = tmp_path / "5006-R-en.manifest.json"
    completed = subprocess.run(
        [
            sys.executable, "-m", "cra_forms", "manifest-from-discovery",
            "--crawl", str(crawl_path), "--form", "5006-R", "--role", "return",
            "--edition", "5006-R-2025-Ontario", "--source-url", pdf_url,
            "--output", str(manifest_path),
        ],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert completed.returncode == 0, completed.stderr
    manifest = json.loads(completed.stdout)
    assert json.loads(manifest_path.read_text(encoding="utf-8")) == manifest
    pdf = ROOT / "data/sources/t1-ontario/5006-r-fill-25e.pdf"
    database = tmp_path / "t1-generated-manifest.sqlite"
    ingested = subprocess.run(
        [
            sys.executable, "-m", "cra_forms", "ingest", "--manifest", str(manifest_path),
            "--pdf", str(pdf), "--database", str(database),
        ],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert ingested.returncode == 0, ingested.stderr
    assert json.loads(ingested.stdout)["status"] == "catalogued_review_required"


def test_bounded_same_language_package_crawl_replays_offline_and_reports_limits(tmp_path, monkeypatch):
    seed_url = "https://www.canada.ca/en/revenue-agency/package.html"
    page_urls = {
        seed_url: """<html><main><h1>Package</h1><p>Package forms</p>
        <a href="/en/revenue-agency/forms/a.html">Form A100</a>
        <a href="/en/revenue-agency/forms/b.html">Form B200</a>
        <a href="/fr/agence-revenu/formulaires/c.html">Form C300</a></main></html>""",
        "https://www.canada.ca/en/revenue-agency/forms/a.html": """<html><main><h1>Form A</h1><p>Form A purpose</p>
        <a href="/en/revenue-agency/forms/a.html">Form A repeated</a>
        <a href="/en/revenue-agency/forms/d.html">Form D second level</a></main></html>""",
        "https://www.canada.ca/en/revenue-agency/forms/b.html": "<html><main><h1>Form B</h1><p>Form B purpose</p></main></html>",
    }

    def fake_discover(url, artifact_dir, **context):
        body = page_urls[url]
        path = tmp_path / (url.rsplit("/", 1)[-1] + ".snapshot.html")
        path.write_text(body, encoding="utf-8")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        result = extract_landing_page(
            body, url, artifact_path=str(path), acquired_at="2026-10-08", **context,
        )
        result["seed"]["sha256"] = digest
        result["seed"]["byte_size"] = path.stat().st_size
        return result

    monkeypatch.setattr(discover_module, "discover_landing_page", fake_discover)
    live = crawl_landing_pages(
        seed_url, tmp_path / "artifacts", form_id="T1-PACKAGE-X", family="T1",
        language="en", seed_kind="package_landing_page", max_pages=3,
    )
    crawl_schema = json.loads(
        (ROOT / "cra_forms/schemas/discovery-crawl-result.schema.json").read_text()
    )
    validate_contract(crawl_schema, live)
    assert live["status"] == "catalogued_review_required"
    assert len(live["pages"]) == 3
    assert live["max_depth"] == 1
    assert {page["discovery"]["seed"]["form_id"] for page in live["pages"]} == {
        "T1-PACKAGE-X", "A", "B",
    }
    statuses = {edge["status"] for edge in live["edges"]}
    assert "cross_language_link_skipped" in statuses
    assert "already_queued_or_seen" in statuses
    assert "depth_limit_reached" in statuses

    malformed_crawl = json.loads(json.dumps(live))
    malformed_crawl["pages"][0]["discovery"]["seed"]["sha256"] = "bad-hash"
    with pytest.raises(ValidationError):
        validate_contract(crawl_schema, malformed_crawl)

    manifest = tmp_path / "crawl.json"
    manifest.write_text(json.dumps(live), encoding="utf-8")
    replay = crawl_landing_pages(
        seed_url, tmp_path / "unused", form_id="T1-PACKAGE-X", family="T1",
        language="en", seed_kind="package_landing_page", max_pages=3,
        snapshot_manifest=live, offline=True,
    )
    validate_contract(crawl_schema, replay)
    assert replay == live

    limited = crawl_landing_pages(
        seed_url, tmp_path / "unused", form_id="T1-PACKAGE-X", family="T1",
        language="en", seed_kind="package_landing_page", max_pages=2,
        snapshot_manifest=live, offline=True,
    )
    validate_contract(crawl_schema, limited)
    assert limited["status"] == "partial_review_required"
    assert any(issue["code"] == "page_limit_reached" for issue in limited["issues"])

    completed = subprocess.run(
        [sys.executable, "-m", "cra_forms", "discover-crawl", "--url", seed_url,
         "--form-id", "T1-PACKAGE-X", "--family", "T1", "--language", "en",
         "--snapshot-manifest", str(manifest), "--offline", "--max-pages", "3"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert completed.returncode == 0, completed.stderr
    cli_result = json.loads(completed.stdout)
    validate_contract(crawl_schema, cli_result)
    assert cli_result == live


def test_t1_national_crawl_can_follow_region_package_pages(tmp_path, monkeypatch):
    seed_url = "https://www.canada.ca/en/revenue-agency/services/forms-publications/tax-packages-years/general-income-tax-benefit-package.html"
    region_url = (
        "https://www.canada.ca/en/revenue-agency/services/forms-publications/"
        "tax-packages-years/general-income-tax-benefit-package/ontario.html"
    )
    form_url = "https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/5006-r.html"
    pages = {
        seed_url: f'<main><h1>T1 packages</h1><p>Choose a package</p><a href="{region_url}">Ontario</a></main>',
        region_url: f'<main><h1>Ontario package</h1><p>Use the T1 return and forms</p><a href="{form_url}">Income Tax and Benefit Return</a></main>',
        form_url: "<main><h1>T1 return</h1><p>Income tax return form</p></main>",
    }

    def fake_discover(url, artifact_dir, **context):
        body = pages[url]
        path = tmp_path / (hashlib.sha256(url.encode()).hexdigest() + ".html")
        path.write_text(body, encoding="utf-8")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        result = extract_landing_page(
            body, url, artifact_path=str(path), acquired_at="2026-10-13", **context,
        )
        result["seed"]["sha256"] = digest
        result["seed"]["byte_size"] = path.stat().st_size
        return result

    monkeypatch.setattr(discover_module, "discover_landing_page", fake_discover)
    live = crawl_landing_pages(
        seed_url, tmp_path / "artifacts", form_id="T1-NATIONAL-2025", family="T1",
        language="en", seed_kind="package_landing_page", max_pages=3,
        max_depth=2, follow_package_pages=True,
    )
    assert live["status"] == "catalogued_review_required"
    assert live["follow_package_pages"] is True
    assert [page["depth"] for page in live["pages"]] == [0, 1, 2]
    region = live["pages"][1]["discovery"]["seed"]
    assert region["seed_kind"] == "package_landing_page"
    assert region["form_id"] == "T1-NATIONAL-2025-REGION-ONTARIO"
    assert live["pages"][2]["discovery"]["seed"]["form_id"] == "5006-R"
    assert [edge["candidate_form_id"] for edge in live["edges"]] == ["ONTARIO", "5006-R"]

    replay = crawl_landing_pages(
        seed_url, tmp_path / "unused", form_id="T1-NATIONAL-2025", family="T1",
        language="en", seed_kind="package_landing_page", max_pages=3,
        max_depth=2, follow_package_pages=True, snapshot_manifest=live, offline=True,
    )
    assert replay == live

    manifest = tmp_path / "t1-national-crawl.json"
    manifest.write_text(json.dumps(live), encoding="utf-8")
    completed = subprocess.run(
        [sys.executable, "-m", "cra_forms", "discover-crawl", "--url", seed_url,
         "--form-id", "T1-NATIONAL-2025", "--family", "T1", "--language", "en",
         "--seed-kind", "package_landing_page", "--max-pages", "3", "--max-depth", "2",
         "--follow-package-pages", "--snapshot-manifest", str(manifest), "--offline"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert completed.returncode == 0, completed.stderr
    assert json.loads(completed.stdout) == live

    french_root_url = (
        "https://www.canada.ca/fr/agence-revenu/services/formulaires-publications/"
        "trousses-impot-toutes-annees-imposition/trousse-generale-impot-prestations.html"
    )
    french_root = extract_landing_page(
        '<main><h1>Obtenir une trousse d’impôt T1</h1><p>Trousse d’impôt 2025</p>'
        '<a href="/fr/agence-revenu/services/formulaires-publications/trousses-impot-toutes-annees-imposition/'
        'trousse-generale-impot-prestations/terre-neuve-labrador.html">Terre-Neuve-et-Labrador</a></main>',
        french_root_url, form_id="T1-NATIONAL-2025", family="T1", language="fr",
        seed_kind="package_landing_page",
    )
    french_region = next(
        resource for resource in french_root["resources"]
        if resource["resource_kind"] == "package_page_candidate"
    )
    assert french_region["candidate_form_id"] == "NEWFOUNDLAND-LABRADOR"


def test_pinned_ontario_package_crawls_preserve_conditional_edges_and_replay():
    results = {}
    for language in ("en", "fr"):
        path = ROOT / f"specs/evidence/discovery-t1-on-crawl-{language}.json"
        recorded = json.loads(path.read_text(encoding="utf-8"))
        results[language] = recorded
        assert recorded["status"] == "catalogued_review_required"
        assert len(recorded["pages"]) == 24
        assert len(recorded["edges"]) == 45
        assert recorded["issues"] == []
        for page in recorded["pages"]:
            seed = page["discovery"]["seed"]
            raw = (ROOT / seed["artifact_path"]).read_bytes()
            assert hashlib.sha256(raw).hexdigest() == seed["sha256"]
        root_seed = recorded["pages"][0]["discovery"]["seed"]
        t2203_edge = next(edge for edge in recorded["edges"] if edge["candidate_form_id"] == "T2203")
        assert t2203_edge["status"] == "queued"
        assert ("income" if language == "en" else "revenu") in t2203_edge["link_context"].casefold()
        t2203_page = next(
            page for page in recorded["pages"]
            if page["discovery"]["seed"]["form_id"] == "T2203"
        )
        assert not any(
            item["resource_kind"] == "fillable_pdf_candidate"
            for item in t2203_page["discovery"]["resources"]
        )
        replayed = crawl_landing_pages(
            root_seed["url"], ROOT, form_id="T1-PACKAGE-ON-2025", family="T1",
            language=language, seed_kind="package_landing_page", max_pages=25,
            max_depth=1, snapshot_manifest=recorded, offline=True,
        )
        assert replayed == recorded
    ids_en = {page["discovery"]["seed"]["form_id"] for page in results["en"]["pages"]}
    ids_fr = {page["discovery"]["seed"]["form_id"] for page in results["fr"]["pages"]}
    assert ids_en == ids_fr


def test_pinned_national_t1_package_inventory_is_bilingual_and_replayable():
    results = {}
    for language in ("en", "fr"):
        path = ROOT / f"specs/evidence/discovery-t1-national-2025-{language}.json"
        recorded = json.loads(path.read_text(encoding="utf-8"))
        results[language] = recorded
        assert recorded["status"] == "catalogued_review_required"
        assert recorded["scope"] == "bounded_same_language_package_and_form_page_crawl"
        assert recorded["follow_package_pages"] is True
        assert len(recorded["pages"]) == 16
        assert recorded["issues"] == []
        page_ids = {page["discovery"]["seed"]["form_id"] for page in recorded["pages"]}
        region_ids = {form_id for form_id in page_ids if "-REGION-" in form_id}
        assert len(region_ids) == 14
        assert "T1248" in page_ids
        for page in recorded["pages"]:
            seed = page["discovery"]["seed"]
            raw = (ROOT / seed["artifact_path"]).read_bytes()
            assert hashlib.sha256(raw).hexdigest() == seed["sha256"]
        root_seed = recorded["pages"][0]["discovery"]["seed"]
        replayed = crawl_landing_pages(
            root_seed["url"], ROOT, form_id="T1-NATIONAL-2025", family="T1",
            language=language, seed_kind="package_landing_page", max_pages=100,
            max_depth=1, follow_package_pages=True,
            snapshot_manifest=recorded, offline=True,
        )
        assert replayed == recorded

    en_ids = {
        page["discovery"]["seed"]["form_id"] for page in results["en"]["pages"]
        if "-REGION-" in page["discovery"]["seed"]["form_id"]
    }
    fr_ids = {
        page["discovery"]["seed"]["form_id"] for page in results["fr"]["pages"]
        if "-REGION-" in page["discovery"]["seed"]["form_id"]
    }
    assert en_ids == fr_ids


@pytest.mark.parametrize("language", ["en", "fr"])
def test_pinned_alberta_package_crawls_reconcile_bilingual_sources_and_replay(language, tmp_path):
    crawl_path = ROOT / f"specs/evidence/discovery-t1-ab-crawl-{language}.json"
    recorded = json.loads(crawl_path.read_text(encoding="utf-8"))
    assert recorded["status"] == "catalogued_review_required"
    assert recorded["scope"] == "bounded_same_language_form_page_crawl"
    assert (len(recorded["pages"]), len(recorded["edges"])) == (19, 35)
    assert recorded["issues"] == []

    root = recorded["pages"][0]["discovery"]
    assert root["seed"]["form_id"] == "T1-PACKAGE-AB-2025"
    assert root["seed"]["language"] == language
    assert root["page_metadata"]["metadata_status"] == "source_text_candidate"
    assert "Alberta" in root["page_metadata"]["title_candidate"]

    forms = {
        edge["candidate_form_id"]
        for edge in recorded["edges"]
        if edge["candidate_form_id"]
    }
    assert {"5009-R", "5009-C", "5009-D", "5009-S2", "5009-S6", "5009-S11"} <= forms
    assert any(edge["candidate_form_id"] == "T2203" for edge in recorded["edges"])
    assert any(edge["status"] == "depth_limit_reached" for edge in recorded["edges"])

    for page in recorded["pages"]:
        seed = page["discovery"]["seed"]
        raw = (ROOT / seed["artifact_path"]).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == seed["sha256"]
        assert seed["language"] == language

    replay = crawl_landing_pages(
        root["seed"]["url"], tmp_path / "unused", form_id="T1-PACKAGE-AB-2025",
        family="T1", language=language, seed_kind="package_landing_page",
        max_pages=25, max_depth=1, snapshot_manifest=recorded, offline=True,
    )
    assert replay == recorded
