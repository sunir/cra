"""A package view exposes discovered documents without inventing applicability."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, ValidationError

from cra_forms.ingest import ingest_pdf
from cra_forms.package import describe_package
from cra_forms.schema_validation import validate_contract

ROOT = Path(__file__).parents[1]


def _ingest(database, relative_path):
    pdf = ROOT / relative_path
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    ingest_pdf(pdf, manifest, database)
    return manifest


def test_national_package_crawl_uses_depth_limited_form_edges(tmp_path):
    database = tmp_path / "national-t1.sqlite"
    manifest = _ingest(database, "data/sources/t1-national/5000-r-fill-25e.pdf")
    crawl = json.loads(
        (ROOT / "specs/evidence/discovery-t1-national-2025-en.json").read_text(encoding="utf-8")
    )

    package = describe_package(
        database, "5000-R", manifest["edition"], "en",
        {"tax_year": 2025, "province": "MB"}, crawl,
    )
    schema = json.loads((ROOT / "specs/schemas/package-result.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    validate_contract(schema, package)
    runtime_schema = ROOT / "cra_forms/schemas/package-result.schema.json"
    assert json.loads(runtime_schema.read_text(encoding="utf-8")) == schema

    malformed = json.loads(json.dumps(package))
    del malformed["primary_return"]["package_membership_evidence"]["source_links"][0]["source_sha256"]
    with pytest.raises(ValidationError):
        validate_contract(schema, malformed)

    malformed_url = json.loads(json.dumps(package))
    malformed_url["primary_return"]["package_membership_evidence"]["source_links"][0]["source_url"] = "https://["
    with pytest.raises(ValidationError):
        validate_contract(schema, malformed_url)

    membership = package["primary_return"]["package_membership_evidence"]
    assert membership["method"] == "exact_return_landing_url_linked_from_package_crawl"
    assert membership["target_url"] == manifest["landing_url"]
    assert any(
        link["source_url"].endswith("/manitoba.html")
        and link["link_text"] == "Income Tax and Benefit Return"
        and link["crawl_status"] == "depth_limit_reached"
        for link in membership["source_links"]
    )

    candidate_ids = {item["target_form_id_candidate"] for item in package["discovered_package_forms"]}
    assert "5000-R" not in candidate_ids
    assert not any(form_id.startswith("T1-NATIONAL-2025-REGION-") for form_id in candidate_ids)
    t2203 = next(item for item in package["discovered_package_forms"]
                 if item["target_form_id_candidate"] == "T2203")
    assert t2203["landing_url"].endswith("/forms/t2203.html")
    assert t2203["title_candidate"] is None
    assert t2203["purpose_candidate"] is None
    assert t2203["fillable_pdf_candidates"] == []
    assert t2203["source_evidence"]["evidence_scope"] == "linked_form_landing_page_not_fetched"
    assert t2203["applicability_status"] == "not_evaluated"


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_alberta_t1_package_automatically_selects_only_pinned_editions(tmp_path, language, suffix):
    database = tmp_path / "return.sqlite"
    manifest = _ingest(database, f"data/sources/t1-alberta/5009-r-fill-25{suffix}.pdf")
    crawl_path = ROOT / f"specs/evidence/discovery-t1-ab-crawl-{language}.json"
    crawl = json.loads(crawl_path.read_text(encoding="utf-8"))
    package = describe_package(
        database, "5009-R", manifest["edition"], language, discovery_crawl=crawl,
    )
    package_path = tmp_path / "package.json"
    package_path.write_text(json.dumps(package), encoding="utf-8")
    completed = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest-package",
         "--crawl", str(crawl_path), "--package", str(package_path),
         "--manifest-root", str(ROOT / "data/sources"),
         "--source-root", str(tmp_path / "selected-sources"),
         "--database", str(tmp_path / "package.sqlite")],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert completed.returncode == 0, completed.stderr
    result = json.loads(completed.stdout)
    assert result["edition_plan_resolution"]["selected"] == 13
    assert result["prepared_count"] == result["ingest_tree"]["artifact_count"] == 13
    assert result["ingest_tree"]["integrity_check"] == "ok"
    assert result["ingest_tree"]["foreign_key_violations"] == 0
    assert any(
        item["form_id"] == "T2203" and item["status"] == "no_fillable_pdf_candidate"
        for item in result["edition_plan_resolution"]["excluded"]
    )


@pytest.mark.parametrize("language", ["en", "fr"])
def test_bc_t1_package_automatically_selects_only_pinned_editions(tmp_path, language):
    database = tmp_path / "return.sqlite"
    manifest_path = ROOT / f"data/sources/t1-bc/5010-r-fill-25{'e' if language == 'en' else 'f'}.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = ROOT / "data/sources/t1-bc/artifacts/pdfs" / f"{manifest['sha256']}.pdf"
    ingest_pdf(pdf, manifest, database)
    crawl_path = ROOT / f"specs/evidence/discovery-t1-bc-crawl-{language}.json"
    crawl = json.loads(crawl_path.read_text(encoding="utf-8"))
    package = describe_package(
        database, "5010-R", manifest["edition"], language,
        {"tax_year": 2025, "province": "BC"}, crawl,
    )
    package_path = tmp_path / "package.json"
    package_path.write_text(json.dumps(package), encoding="utf-8")
    completed = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest-package",
         "--crawl", str(crawl_path), "--package", str(package_path),
         "--manifest-root", str(ROOT / "data/sources"),
         "--source-root", str(tmp_path / "selected-sources"),
         "--database", str(tmp_path / "package.sqlite")],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert completed.returncode == 0, completed.stderr
    result = json.loads(completed.stdout)
    assert result["edition_plan_resolution"]["selected"] == 13
    assert result["prepared_count"] == result["ingest_tree"]["artifact_count"] == 13
    assert result["ingest_tree"]["integrity_check"] == "ok"
    assert result["ingest_tree"]["foreign_key_violations"] == 0
    assert any(
        item["form_id"] == "T2203" and item["status"] == "no_fillable_pdf_candidate"
        for item in result["edition_plan_resolution"]["excluded"]
    )


def test_t1_package_links_return_value_to_catalogued_t4_box_without_claiming_applicability(tmp_path):
    database = tmp_path / "catalog.sqlite"
    for language, suffix in (("en", "e"), ("fr", "f")):
        t1 = _ingest(database, f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf")
        _ingest(database, f"data/sources/t4/t4-fill-25{suffix}.pdf")
        schedule = _ingest(database, f"data/sources/t1-ontario/5006-c-fill-25{suffix}.pdf")
        capital_gains = _ingest(database, f"data/sources/t1-ontario/5000-s3-fill-25{suffix}.pdf")
        discovery_crawl = json.loads(
            (ROOT / f"specs/evidence/discovery-t1-on-crawl-{language}.json").read_text(encoding="utf-8")
        )
        result = describe_package(
            database, "5006-R", t1["edition"], language,
            {"tax_year": 2025, "province": "ON"},
            discovery_crawl,
        )

        assert result["operation"] == "package"
        assert result["status"] == "partial_inventory"
        assert result["context"] == {"tax_year": 2025, "province": "ON"}
        assert len(result["discovered_package_forms"]) == 22
        on428 = next(
            item for item in result["discovered_package_forms"]
            if item["target_form_id_candidate"] == "5006-C"
        )
        assert on428["title_candidate"] == schedule["title"]
        assert on428["purpose_candidate"] == schedule["purpose"]
        assert on428["catalog_status"] == "catalogued"
        assert (on428["catalogued_family"], on428["catalogued_role"]) == ("T1", "schedule")
        assert on428["applicability_status"] == "not_evaluated"
        assert on428["matching_target_artifacts"][0]["sha256"] == schedule["sha256"]
        assert on428["matching_target_artifacts"][0]["fill_status"] == "supported"
        assert len(on428["fillable_pdf_candidates"]) == 1
        assert on428["fillable_pdf_candidates"][0]["url"] == schedule["source_url"]
        schedule3 = next(
            item for item in result["discovered_package_forms"]
            if item["target_form_id_candidate"] == "5000-S3"
        )
        assert schedule3["title_candidate"] == capital_gains["title"]
        assert schedule3["purpose_candidate"] == capital_gains["purpose"]
        assert schedule3["catalog_status"] == "catalogued"
        assert (schedule3["catalogued_family"], schedule3["catalogued_role"]) == ("T1", "schedule")
        assert schedule3["applicability_status"] == "not_evaluated"
        assert schedule3["matching_target_artifacts"][0]["sha256"] == capital_gains["sha256"]
        assert schedule3["matching_target_artifacts"][0]["fill_status"] == "supported"
        assert len(schedule3["fillable_pdf_candidates"]) == 1
        assert schedule3["fillable_pdf_candidates"][0]["url"] == capital_gains["source_url"]
        t2203 = next(
            item for item in result["discovered_package_forms"]
            if item["target_form_id_candidate"] == "T2203"
        )
        assert t2203["catalog_status"] == "target_not_ingested"
        assert t2203["catalogued_family"] is None and t2203["catalogued_role"] is None
        assert t2203["fillable_pdf_candidates"] == []
        if language == "en":
            crawl_path = ROOT / "specs/evidence/discovery-t1-on-crawl-en.json"
            cli = subprocess.run(
                [
                    sys.executable, "-m", "cra_forms", "package", "--form", "5006-R",
                    "--edition", t1["edition"], "--language", "en", "--database", str(database),
                    "--discovery-crawl", str(crawl_path),
                ],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            assert cli.returncode == 0, cli.stderr
            cli_result = json.loads(cli.stdout)
            assert cli_result["discovered_package_forms"] == result["discovered_package_forms"]
            package_path = tmp_path / "package-result.json"
            package_path.write_text(json.dumps(result), encoding="utf-8")
            package_ingest = subprocess.run(
                [sys.executable, "-m", "cra_forms", "ingest-package",
                 "--crawl", str(crawl_path), "--package", str(package_path),
                 "--manifest-root", str(ROOT / "data/sources"),
                 "--source-root", str(tmp_path / "full-package-sources"),
                 "--database", str(tmp_path / "full-package.sqlite")],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            assert package_ingest.returncode == 0, package_ingest.stderr
            package_batch = json.loads(package_ingest.stdout)
            assert package_batch["edition_plan_resolution"]["selected"] == 21
            assert any(
                item["form_id"] == "T2203" and item["status"] == "no_fillable_pdf_candidate"
                for item in package_batch["edition_plan_resolution"]["excluded"]
            )
            assert package_batch["prepared_count"] == 21
            assert package_batch["ingest_tree"]["artifact_count"] == 21
            assert package_batch["ingest_tree"]["integrity_check"] == "ok"
            assert package_batch["ingest_tree"]["foreign_key_violations"] == 0
        candidate = next(
            item for item in result["dependencies"]
            if item["target_form_id_candidate"] == "T4" and item["target_identifier"] == "14"
        )
        assert candidate["target_identifier_kind"] == "box"
        assert candidate["catalog_status"] == "catalogued"
        assert candidate["matching_target_artifacts"]
        target_artifact = candidate["matching_target_artifacts"][0]
        assert target_artifact["read_status"] == "supported"
        assert target_artifact["fill_status"] == "supported"
        assert target_artifact["target_field_resolution_status"] == "shared_global_value"
        assert len(target_artifact["target_field_candidates"]) == 2
        paths = [field["template_path"] for field in target_artifact["target_field_candidates"]]
        assert any("Slip1.Box14" in path for path in paths)
        assert any("Slip2.Box14" in path for path in paths)
        assert all(field["dataset_path_candidate"] == "form1.Slip1Box14"
                   for field in target_artifact["target_field_candidates"])
        mapped = [field for field in target_artifact["target_field_candidates"] if field["field_id"]]
        assert len(mapped) == 1
        assert ".Slip1." in mapped[0]["template_path"]
        assert mapped[0]["access"] != "protected"
        assert candidate["applicability_status"] == "not_evaluated"
        assert candidate["logic_status"] == "written_only"


def test_t2_package_cli_retains_unresolved_schedule_candidates(tmp_path):
    database = tmp_path / "catalog.sqlite"
    t2 = _ingest(database, "data/sources/t2/t2-fill-26e.pdf")
    _ingest(database, "data/sources/t2/t2-fill-26f.pdf")
    for language in ("en", "fr"):
        result = subprocess.run(
            [
                sys.executable, "-m", "cra_forms", "package", "--form", "T2",
                "--edition", t2["edition"], "--language", language, "--database", str(database),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )

        assert result.returncode == 0, result.stderr
        contract = json.loads(result.stdout)
        assert contract["primary_return"]["form"]["form_id"] == "T2"
        assert contract["primary_return"]["language"] == language
        assert contract["status"] == "partial_inventory"
        assert contract["applicability_status"] == "not_evaluated"
        sch100 = next(item for item in contract["dependencies"] if item["target_form_id_candidate"] == "T2SCH100")
        assert sch100["catalog_status"] == "target_not_ingested"
        assert sch100["matching_target_artifacts"] == []
        assert sch100["logic_status"] == "written_only"
        assert any(item["catalog_status"] == "target_not_ingested" for item in contract["dependencies"])

    schema = json.loads((ROOT / "specs/schemas/package-result.schema.json").read_text(encoding="utf-8"))
    assert schema["properties"]["operation"]["const"] == "package"
    assert set(schema["required"]) <= contract.keys()
    assert contract["tax_validation_status"] == "not_implemented"
