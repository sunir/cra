"""Review-only automatic XFA mapping proposals from native form evidence."""

from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import jsonschema
import pytest

from cra_forms.ingest import ingest_pdf
from cra_forms.catalog import describe_form
from cra_forms.runtime import fill_form, read_form
from cra_forms.xfa_mapping_draft import draft_xfa_mapping_proposal
from cra_forms.xfa_mapping_review import (
    merge_reviewed_xfa_fragment,
    review_xfa_mapping_proposal,
)

ROOT = Path(__file__).parents[1]


def test_review_accepts_date_value_type_for_native_xfa_date_input():
    proposal = {
        "operation": "draft_xfa_mapping_proposal",
        "status": "review_required",
        "semantic_mappings_created": False,
        "source_sha256": "a" * 64,
        "artifact": {"form_id": "TEST", "edition_id": "TEST-1", "language": "en"},
        "mappings": [{
            "template_path": "form1.Page1.DateField",
            "input_type": "date",
            "control_type": "dateTimeEdit",
            "format_picture": "text{9999-99-99}",
            "accessible_label": "Effective date. Year 4 digits. Month 2 digits. Day 2 digits.",
            "pdf_binding_status": "unique_canonical_path_candidate",
            "pdf_binding_candidates": [{
                "pdf_field_name": "form1[0].Page1[0].DateField[0]",
                "pdf_field_type": "/Tx",
                "widgets": [{"widget_index": 1}],
            }],
            "dataset_match_status": "unique_name_candidate",
            "access": "open",
        }],
    }
    fragment = review_xfa_mapping_proposal(proposal, "reviewer", [{
        "template_path": "form1.Page1.DateField",
        "decision": "approve",
        "identifier_kind": "line",
        "printed_identifier": "102",
        "occurrence": 0,
        "value_type": "date",
    }])
    assert fragment["xfa_field_mappings"][0]["value_type"] == "date"


def test_review_accepts_numeric_amount_identifier_for_xfa_field():
    proposal = {
        "operation": "draft_xfa_mapping_proposal",
        "status": "review_required",
        "semantic_mappings_created": False,
        "source_sha256": "b" * 64,
        "artifact": {"form_id": "TEST", "edition_id": "TEST-1", "language": "en"},
        "mappings": [{
            "template_path": "form1.Page2.CoownerAmount",
            "input_type": "decimal",
            "control_type": "numericEdit",
            "format_picture": "num{zz,zzz,zz9.99}",
            "accessible_label": "Amount 2. Co-owners. Calculate your share from line 9369.",
            "pdf_binding_status": "unique_canonical_path_candidate",
            "pdf_binding_candidates": [{
                "pdf_field_name": "form1[0].Page2[0].CoownerAmount[0]",
                "pdf_field_type": "/Tx",
                "widgets": [{"widget_index": 2}],
            }],
            "dataset_match_status": "unique_name_candidate",
            "access": "open",
        }],
    }
    fragment = review_xfa_mapping_proposal(proposal, "reviewer", [{
        "template_path": "form1.Page2.CoownerAmount",
        "decision": "approve",
        "identifier_kind": "amount",
        "printed_identifier": "2",
        "occurrence": 0,
        "value_type": "decimal",
    }])
    assert fragment["xfa_field_mappings"][0]["identifier_kind"] == "amount"
    assert fragment["xfa_field_mappings"][0]["printed_identifier"] == "2"


def test_t776_amount_two_can_be_reviewed_into_the_normalized_catalog(tmp_path):
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t776/source.json")
        .read_text(encoding="utf-8")
    )
    localized = source["languages"]["en"]
    manifest_path = ROOT / "data/sources/t1-inputs/t776/en/t776-fill-25e.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["sha256"] = localized["pdf_sha256"]
    pdf = ROOT / localized["pdf_path"]

    structural_db = tmp_path / "t776-structural.sqlite"
    intake = ingest_pdf(pdf, manifest, structural_db)
    proposal = draft_xfa_mapping_proposal(structural_db, intake["sha256"])
    amount_two = next(
        item for item in proposal["mappings"]
        if (item.get("accessible_label") or "").casefold().startswith("amount 2")
    )
    assert amount_two["identifier_kind_candidate"] == "amount"
    assert amount_two["printed_identifier_candidate"] == "2"
    assert amount_two["pdf_binding_status"] == "unique_canonical_path_candidate"

    decisions = []
    for candidate in proposal["mappings"]:
        if candidate["template_path"] == amount_two["template_path"]:
            decisions.append({
                "template_path": candidate["template_path"],
                "decision": "approve",
                "identifier_kind": "amount",
                "printed_identifier": "2",
                "occurrence": 0,
                "value_type": "decimal",
                "binding_mode": "acroform_only",
            })
        else:
            decisions.append({
                "template_path": candidate["template_path"],
                "decision": "exclude",
                "rationale": "Outside the focused T776 amount-two normalization regression.",
            })
    fragment = review_xfa_mapping_proposal(proposal, "test-reviewer", decisions)
    reviewed_manifest = merge_reviewed_xfa_fragment(manifest, fragment)
    normalized_db = tmp_path / "t776-normalized.sqlite"
    normalized = ingest_pdf(pdf, reviewed_manifest, normalized_db)
    assert normalized["sha256"] == intake["sha256"]
    assert normalized["read_ready"] is False
    assert normalized["fill_ready"] is False

    with sqlite3.connect(normalized_db) as db:
        field = db.execute(
            "SELECT s.field_id,s.normalization_status,b.template_path,b.pdf_match_status "
            "FROM semantic_fields s JOIN field_bindings b USING(field_id) "
            "WHERE s.form_id='T776' AND s.edition_id='T776-2025' "
            "AND s.identifier_kind='amount' AND s.printed_identifier='2' AND s.occurrence=0",
        ).fetchone()
        assert field is not None
        assert field[1] == "candidate"
        assert field[2] == amount_two["template_path"]
        assert field[3] == "unique_exact_path"
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_draft_xfa_mapping_proposal_cli_is_review_only_and_schema_valid(tmp_path):
    source = ROOT / "data/sources/t2-indexed/T2SCH301/en"
    manifest_path = next(source.glob("*.manifest.json"))
    pinned_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest = {key: value for key, value in pinned_manifest.items()
                if key not in {"xfa_field_mappings", "capability_scope", "mapping_review_evidence"}}
    pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")
    database = tmp_path / "proposal.sqlite"
    ingested = ingest_pdf(pdf_path, manifest, database)
    assert ingested["has_xfa"] is True
    assert ingested["read_ready"] is False

    with sqlite3.connect(database) as db:
        before = db.execute("select count(*) from semantic_fields").fetchone()[0]
    output = tmp_path / "proposals.json"
    result = subprocess.run(
        [sys.executable, "-m", "cra_forms", "draft-xfa-mappings",
         "--database", str(database), "--sha256", manifest["sha256"],
         "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    proposal = json.loads(output.read_text(encoding="utf-8"))
    schema = json.loads((ROOT / "cra_forms/schemas/xfa-mapping-proposal.schema.json").read_text())
    jsonschema.Draft202012Validator.check_schema(schema)
    jsonschema.validate(proposal, schema)

    assert proposal["operation"] == "draft_xfa_mapping_proposal"
    assert proposal["artifact"]["form_id"] == "T2SCH301"
    assert proposal["source_sha256"] == manifest["sha256"]
    assert proposal["counts"] == {
        "xfa_fields": 12,
        "mapping_candidates": 10,
        "excluded_controls": 2,
        "unique_pdf_binding_candidates": 10,
        "exact_path_pdf_bindings": 9,
        "nested_path_pdf_bindings": 1,
        "unresolved_pdf_binding_candidates": 0,
    }
    assert proposal["semantic_mappings_created"] is False
    assert proposal["writable"] is False
    assert all(field["review_status"] == "review_required" and field["writable"] is False
               for field in proposal["mappings"])
    line120 = next(field for field in proposal["mappings"]
                   if field["printed_identifier_candidate"] == "120")
    assert line120["value_type_candidate"] == "decimal"
    assert any(field["pdf_binding_status"] == "unique_nested_path_candidate"
               for field in proposal["mappings"])
    assert line120["nearby_page_text_candidates"]
    assert all(item["distance_points"] <= 48
               for item in line120["nearby_page_text_candidates"])
    assert all(item["coordinate_space"] == "pymupdf_page_top_left_points"
               for item in line120["nearby_page_text_candidates"])
    assert line120["nearby_page_text_candidates"] == sorted(
        line120["nearby_page_text_candidates"], key=lambda item: item["distance_points"]
    )

    with sqlite3.connect(database) as db:
        after = db.execute("select count(*) from semantic_fields").fetchone()[0]
    assert after == before


def test_unlabeled_t2_schedule14_cells_include_nearby_printed_text_evidence(tmp_path):
    source = ROOT / "data/sources/t2-indexed/T2SCH14/en"
    manifest_path = next(source.glob("*.manifest.json"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest = {key: value for key, value in manifest.items()
                if key not in {"xfa_field_mappings", "capability_scope", "mapping_review_evidence"}}
    pdf_path = manifest_path.with_name(
        manifest_path.name.removesuffix(".manifest.json") + ".pdf"
    )
    database = tmp_path / "schedule14-structural.sqlite"
    result = ingest_pdf(pdf_path, manifest, database)
    assert result["has_xfa"] is True
    assert result["read_ready"] is False

    proposal = draft_xfa_mapping_proposal(database, manifest["sha256"])
    assert proposal["counts"]["mapping_candidates"] == 108
    candidate = next(
        item for item in proposal["mappings"]
        if item["accessible_label"] == "Cell3"
        and any(span["text"] == "Royalties"
                for span in item["nearby_page_text_candidates"])
    )
    nearby_text = {span["text"] for span in candidate["nearby_page_text_candidates"]}
    assert "300" in nearby_text
    assert "Royalties" in nearby_text
    assert any(
        item["printed_identifier_text_candidate"] == "300"
        and item["localized_label_text_candidate"] == "Royalties"
        and item["review_status"] == "review_required"
        for item in candidate["page_text_identity_candidates"]
    )
    assert candidate["review_status"] == "review_required"
    assert candidate["writable"] is False
    assert proposal["semantic_mappings_created"] is False

    with sqlite3.connect(database) as db:
        assert db.execute("SELECT count(*) FROM semantic_fields").fetchone()[0] == 0


def test_xfa_mapping_queue_batches_catalogued_artifacts_without_promoting_them(tmp_path):
    database = tmp_path / "queue.sqlite"
    manifests = []
    for language in ("en", "fr"):
        source = ROOT / "data/sources/t2-indexed/T2SCH301" / language
        manifest_path = next(source.glob("*.manifest.json"))
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        # Start from structural evidence only, as the batch stage does for new forms.
        manifest = {key: value for key, value in manifest.items()
                    if key not in {"xfa_field_mappings", "capability_scope", "mapping_review_evidence"}}
        pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")
        ingest_pdf(pdf_path, manifest, database)
        manifests.append(manifest)

    with sqlite3.connect(database) as db:
        before = {
            table: db.execute(f"select count(*) from {table}").fetchone()[0]
            for table in ("semantic_fields", "edition_capabilities")
        }

    output_dir = tmp_path / "review-queue"
    command = subprocess.run(
        [sys.executable, "-m", "cra_forms", "draft-xfa-mapping-queue",
         "--database", str(database), "--output-dir", str(output_dir)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert command.returncode == 0, command.stderr
    result = json.loads((output_dir / "index.json").read_text(encoding="utf-8"))
    summary = json.loads(command.stdout)

    assert result["status"] == "review_required"
    assert result["counts"]["xfa_artifacts"] == 2
    assert result["counts"]["proposals_written"] == 2
    assert result["counts"]["failed"] == 0
    assert result["counts"]["mapping_candidates"] == 20
    assert result["semantic_mappings_created"] is False
    assert result["capabilities_promoted"] is False
    assert summary["counts"] == result["counts"]
    assert (output_dir / "index.json").is_file()
    assert {item["language"] for item in result["artifacts"]} == {"en", "fr"}
    for item in result["artifacts"]:
        proposal = json.loads((output_dir / item["proposal"]).read_text(encoding="utf-8"))
        assert proposal["source_sha256"] == item["sha256"]
        assert proposal["semantic_mappings_created"] is False
        assert all(candidate["review_status"] == "review_required"
                   and candidate["writable"] is False for candidate in proposal["mappings"])

    with sqlite3.connect(database) as db:
        after = {
            table: db.execute(f"select count(*) from {table}").fetchone()[0]
            for table in before
        }
    assert after == before


@pytest.mark.parametrize("language", ["en", "fr"])
def test_unreviewed_xfa_pdf_can_be_structurally_read_without_llm(tmp_path, language):
    source = ROOT / "data/sources/t2-indexed/T2SCH301" / language
    manifest_path = next(source.glob("*.manifest.json"))
    pinned_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest = {key: value for key, value in pinned_manifest.items()
                if key not in {"xfa_field_mappings", "capability_scope", "mapping_review_evidence"}}
    pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")
    database = tmp_path / "unreviewed-read.sqlite"
    ingest_result = ingest_pdf(pdf_path, manifest, database)
    assert ingest_result["read_ready"] is False

    with sqlite3.connect(database) as db:
        db.row_factory = sqlite3.Row
        field = dict(db.execute(
            "SELECT template_path, dataset_path_candidate, accessible_label, input_type "
            "FROM xfa_fields WHERE template_path LIKE '%BusinessNumber' "
            "AND dataset_match_status='unique_name_candidate' LIMIT 1"
        ).fetchone())
    assert field["dataset_path_candidate"]
    assert field["accessible_label"]

    # Fill by the exact raw XFA path and exercise the public fill/readback path.
    values_path = tmp_path / "values.json"
    values_path.write_text(json.dumps({field["template_path"]: "123456789RC0001"}), encoding="utf-8")
    completed_pdf = tmp_path / "completed.pdf"
    fill_command = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill", "--template", str(pdf_path),
         "--values", str(values_path), "--output", str(completed_pdf),
         "--form", manifest["form_id"], "--edition", manifest["edition"],
         "--language", language, "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert fill_command.returncode == 0, fill_command.stderr
    fill_result = json.loads(fill_command.stdout)
    assert fill_result["status"] == "written_with_readback"
    assert fill_result["readback"] == {field["template_path"]: "123456789RC0001"}

    command = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read", "--pdf", str(completed_pdf),
         "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert command.returncode == 0, command.stderr
    result = json.loads(command.stdout)

    assert result["status"] == "partial"
    assert result["coverage"]["read_capability_status"] == "unsupported_xfa"
    extracted = next(item for item in result["fields"] if item["field_id"] == field["template_path"])
    assert extracted["description"] == field["accessible_label"]
    assert extracted["value_type"] == field["input_type"]
    assert extracted["value"] == "123456789RC0001"
    assert extracted["value_status"] == "present"
    assert extracted["dataset_path"] == field["dataset_path_candidate"]
    assert extracted["evidence"]
    assert extracted["evidence"][0]["bbox"]


@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_unreviewed_t1_schedule3_field_can_be_described_filled_and_read_back(
    tmp_path, language, suffix,
):
    manifest_path = ROOT / f"data/sources/t1-ontario/5000-s3-fill-25{suffix}.manifest.json"
    pinned_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest = {key: value for key, value in pinned_manifest.items()
                if key not in {"xfa_field_mappings", "capability_scope", "mapping_review_evidence"}}
    pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")
    database = tmp_path / f"t1-schedule3-{language}.sqlite"
    ingest_result = ingest_pdf(pdf_path, manifest, database)
    assert ingest_result["read_ready"] is False

    described = subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe", "--form", "5000-S3",
         "--edition", manifest["edition"], "--language", language,
         "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    candidate = next(
        field for field in contract["semantic_fields"]
        if field["field_id"].endswith("transaction_detail:qualified_shares_name:text")
    )
    assert candidate["value_type"] == "text"
    assert candidate["description"]

    values_path = tmp_path / f"t1-values-{language}.json"
    values_path.write_text(json.dumps({candidate["field_id"]: "Acme Corporation"}), encoding="utf-8")
    output_pdf = tmp_path / f"t1-filled-{language}.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill", "--template", str(pdf_path),
         "--values", str(values_path), "--output", str(output_pdf),
         "--form", manifest["form_id"], "--edition", manifest["edition"],
         "--language", language, "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert filled.returncode == 0, filled.stderr
    fill_result = json.loads(filled.stdout)
    assert fill_result["status"] == "written_with_readback"
    assert fill_result["readback"] == {candidate["field_id"]: "Acme Corporation"}

    read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read", "--pdf", str(output_pdf),
         "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert read.returncode == 0, read.stderr
    read_result = json.loads(read.stdout)
    assert read_result["coverage"]["read_capability_status"] == "unsupported_xfa"
    extracted = next(field for field in read_result["fields"]
                     if field["field_id"] == candidate["field_id"])
    assert extracted["value"] == "Acme Corporation"
    assert extracted["value_status"] == "present"
    assert extracted["description"] == candidate["description"]
    assert extracted["evidence"]
    assert extracted["evidence"][0]["bbox"]


@pytest.mark.parametrize(("form_id", "template_path"), [
    ("T2SCH346", "form1.Page1.Prt1_SF.Higher_rate_sf.Amt_1G"),
    ("T2SCH322", "form1.Page3.P3.ID_2B_sf.Amt_3C_Inst_1"),
])
def test_unreadable_xfa_dataset_path_does_not_abort_other_fields(
    tmp_path, form_id, template_path,
):
    source = ROOT / "data/sources/t2-indexed" / form_id / "en"
    manifest_path = next(source.glob("*.manifest.json"))
    pinned_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest = {key: value for key, value in pinned_manifest.items()
                if key not in {"xfa_field_mappings", "capability_scope", "mapping_review_evidence"}}
    pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")
    database = tmp_path / f"{form_id}.sqlite"
    ingest_pdf(pdf_path, manifest, database)

    command = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read", "--pdf", str(pdf_path),
         "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert command.returncode == 0, command.stderr
    result = json.loads(command.stdout)
    assert result["fields"]
    failed_field = next(field for field in result["fields"]
                        if field["template_path"] == template_path)
    assert failed_field["value"] is None
    assert failed_field["value_status"] == "dataset_value_unavailable"
    assert failed_field["checks"][0]["code"] == "xfa_dataset_read_failed"
    assert "missing or ambiguous" in failed_field["checks"][0]["detail"]
    assert result["status"] == "partial"
    assert result["coverage"]["read_capability_status"] == "unsupported_xfa"
    assert any(
        field["field_id"] != failed_field["field_id"]
        and field["value_status"] in {"blank", "present"}
        for field in result["fields"]
    )


def test_draft_xfa_type_and_binding_candidates_match_schedule88_reviewed_contract(tmp_path):
    source = ROOT / "data/sources/t2-indexed/T2SCH88/en"
    manifest_path = next(source.glob("*.manifest.json"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")
    database = tmp_path / "schedule88-proposal.sqlite"
    ingest_pdf(pdf_path, manifest, database)

    proposal = draft_xfa_mapping_proposal(database, manifest["sha256"])
    schema = json.loads((ROOT / "cra_forms/schemas/xfa-mapping-proposal.schema.json").read_text())
    jsonschema.validate(proposal, schema)
    declared_types = {
        item["template_path"]: item["value_type"]
        for item in manifest["xfa_field_mappings"]
    }
    proposed_types = {
        item["template_path"]: item["value_type_candidate"]
        for item in proposal["mappings"]
    }
    assert proposed_types == declared_types
    assert proposal["counts"]["mapping_candidates"] == 10
    assert proposal["counts"]["unique_pdf_binding_candidates"] == 10
    assert proposal["counts"]["nested_path_pdf_bindings"] == 1
    assert proposal["semantic_mappings_created"] is False


def test_draft_xfa_value_types_align_across_t2_schedule301_languages(tmp_path):
    database = tmp_path / "schedule301-bilingual.sqlite"
    proposals = {}
    for language in ("en", "fr"):
        source = ROOT / "data/sources/t2-indexed/T2SCH301" / language
        manifest_path = next(source.glob("*.manifest.json"))
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")
        ingest_pdf(pdf_path, manifest, database)
        proposals[language] = draft_xfa_mapping_proposal(database, manifest["sha256"])

    english = {item["template_path"]: item["value_type_candidate"]
               for item in proposals["en"]["mappings"]}
    french = {item["template_path"]: item["value_type_candidate"]
              for item in proposals["fr"]["mappings"]}
    assert english == french
    assert len(english) == 10
    line120 = next(item for item in proposals["fr"]["mappings"]
                   if item["printed_identifier_candidate"] == "120")
    assert line120["value_type_candidate"] == "decimal"


def test_reviewed_xfa_proposal_cli_emits_ingestible_manifest_fragment(tmp_path):
    source = ROOT / "data/sources/t2-indexed/T2SCH88/en"
    manifest_path = next(source.glob("*.manifest.json"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")
    proposal_db = tmp_path / "proposal.sqlite"
    ingest_pdf(pdf_path, manifest, proposal_db)
    proposal = draft_xfa_mapping_proposal(proposal_db, manifest["sha256"])
    proposal_path = tmp_path / "proposal.json"
    proposal_path.write_text(json.dumps(proposal), encoding="utf-8")

    reviewed_by_path = {item["template_path"]: item for item in manifest["xfa_field_mappings"]}
    decisions = []
    for index, candidate in enumerate(proposal["mappings"]):
        expected = reviewed_by_path[candidate["template_path"]]
        decision = {
            "template_path": candidate["template_path"],
            "decision": "approve",
            "value_type": expected["value_type"],
        }
        if index == 0:
            # Exercise the printed-box identifier path through review and ingest.
            decision.update(identifier_kind="box", printed_identifier="A1", occurrence=0)
        else:
            decision["semantic_key"] = expected["semantic_key"]
        decisions.append(decision)
    review_path = tmp_path / "review.json"
    review_path.write_text(json.dumps({"reviewer": "test-reviewer", "decisions": decisions}),
                           encoding="utf-8")
    fragment_path = tmp_path / "manifest-fragment.json"
    result = subprocess.run(
        [sys.executable, "-m", "cra_forms", "review-xfa-mappings",
         "--proposal", str(proposal_path), "--review", str(review_path),
         "--output", str(fragment_path)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    fragment = json.loads(fragment_path.read_text(encoding="utf-8"))
    assert fragment["approved_mapping_count"] == 10
    assert fragment["applied_to_catalog"] is False
    assert fragment["capability_promoted"] is False

    # The reviewer command can merge only matching, hash-pinned decisions into a
    # manifest that is immediately consumable by the normal ingestion CLI.
    reviewed_manifest_path = tmp_path / "reviewed.manifest.json"
    merged = subprocess.run(
        [sys.executable, "-m", "cra_forms", "review-xfa-mappings",
         "--proposal", str(proposal_path), "--review", str(review_path),
         "--manifest-input", str(manifest_path), "--output", str(reviewed_manifest_path)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert merged.returncode == 0, merged.stderr
    reviewed_manifest = json.loads(reviewed_manifest_path.read_text(encoding="utf-8"))
    assert reviewed_manifest["mapping_review_evidence"]["reviewer"] == "test-reviewer"
    assert len(reviewed_manifest["xfa_field_mappings"]) == 10

    mismatched_manifest_path = tmp_path / "mismatched.manifest.json"
    mismatched_manifest = {**manifest, "sha256": "0" * 64}
    mismatched_manifest_path.write_text(json.dumps(mismatched_manifest), encoding="utf-8")
    rejected_output = tmp_path / "must-not-exist.manifest.json"
    rejected = subprocess.run(
        [sys.executable, "-m", "cra_forms", "review-xfa-mappings",
         "--proposal", str(proposal_path), "--review", str(review_path),
         "--manifest-input", str(mismatched_manifest_path), "--output", str(rejected_output)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert rejected.returncode == 2
    assert "artifact identity does not match" in rejected.stderr
    assert not rejected_output.exists()

    reviewed_database = tmp_path / "reviewed.sqlite"
    ingested = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest", "--manifest", str(reviewed_manifest_path),
         "--pdf", str(pdf_path), "--database", str(reviewed_database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert ingested.returncode == 0, ingested.stderr
    ingest_result = json.loads(ingested.stdout)
    assert ingest_result["read_ready"] is True
    assert ingest_result["fill_ready"] is True
    contract = describe_form(reviewed_database, "T2SCH88", "en", manifest["edition"])
    assert len(contract["semantic_fields"]) == 10
    assert any(field["field_id"].endswith(":box:A1:0:" + field["value_type"])
               for field in contract["semantic_fields"])


def test_bilingual_reuse_suggests_source_reviewed_meaning_for_exact_target_paths(tmp_path):
    source_path = next((ROOT / "data/sources/t2-indexed/T2SCH88/en").glob("*.manifest.json"))
    target_path = next((ROOT / "data/sources/t2-indexed/T2SCH88/fr").glob("*.manifest.json"))
    source_manifest = json.loads(source_path.read_text(encoding="utf-8"))
    target_manifest = json.loads(target_path.read_text(encoding="utf-8"))
    source_pdf = source_path.with_name(source_path.name.removesuffix(".manifest.json") + ".pdf")
    target_pdf = target_path.with_name(target_path.name.removesuffix(".manifest.json") + ".pdf")
    database = tmp_path / "bilingual-reuse.sqlite"
    ingest_pdf(source_pdf, source_manifest, database)
    # Keep target semantic mappings out so only target-native structure is proposed.
    target_unmapped = {key: value for key, value in target_manifest.items()
                       if key not in {"xfa_field_mappings", "capability_scope"}}
    target_ingested = ingest_pdf(target_pdf, target_unmapped, database)
    assert target_ingested["read_ready"] is False
    source_proposal = draft_xfa_mapping_proposal(database, source_manifest["sha256"])
    target_proposal = draft_xfa_mapping_proposal(database, target_manifest["sha256"])
    source_proposal_path = tmp_path / "source-proposal.json"
    source_proposal_path.write_text(json.dumps(source_proposal), encoding="utf-8")
    proposal_path = tmp_path / "target-proposal.json"
    proposal_path.write_text(json.dumps(target_proposal), encoding="utf-8")
    output_path = tmp_path / "reuse-suggestions.json"
    completed = subprocess.run(
        [sys.executable, "-m", "cra_forms", "suggest-bilingual-xfa-reuse",
         "--source-manifest", str(source_path), "--target-proposal", str(proposal_path),
         "--source-proposal", str(source_proposal_path),
         "--output", str(output_path)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert completed.returncode == 0, completed.stderr
    result = json.loads(output_path.read_text(encoding="utf-8"))
    assert result["status"] == "review_required"
    assert result["semantic_mappings_created"] is False
    assert result["capability_promoted"] is False
    assert result["counts"] == {"mapping_suggestions": 10, "unresolved_candidates": 0}
    assert {item["suggested_semantic_key"] for item in result["suggestions"]} == {
        item["semantic_key"] for item in source_manifest["xfa_field_mappings"]
    }
    assert sum(item["match_method"] == "unique_same_page_widget_geometry"
               for item in result["suggestions"]) == 7
    assert all(item["source_template_path"] != item["template_path"]
               for item in result["suggestions"]
               if item["match_method"] == "unique_same_page_widget_geometry")
    assert all(item.get("geometry_max_edge_delta_points", 0) <= 10
               for item in result["suggestions"])
    assert all(item["review_status"] == "review_required" for item in result["suggestions"])
    assert all(item["target_accessible_label"] for item in result["suggestions"])

    # Explicit reviewer acceptance feeds the ordinary manifest and capability gate.
    review_path = tmp_path / "accepted-reuse.json"
    review_path.write_text(json.dumps({
        "reviewer": "bilingual-review-test",
        "decisions": [item["review_decision_candidate"] for item in result["suggestions"]],
    }), encoding="utf-8")
    fragment_path = tmp_path / "reviewed-fragment.json"
    reviewed = subprocess.run(
        [sys.executable, "-m", "cra_forms", "review-xfa-mappings",
         "--proposal", str(proposal_path), "--review", str(review_path),
         "--output", str(fragment_path)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert reviewed.returncode == 0, reviewed.stderr
    fragment = json.loads(fragment_path.read_text(encoding="utf-8"))
    reviewed_manifest = {**target_manifest, "xfa_field_mappings": fragment["xfa_field_mappings"]}
    final_database = tmp_path / "promoted-french.sqlite"
    result_ingest = ingest_pdf(target_pdf, reviewed_manifest, final_database)
    assert result_ingest["read_ready"] is True
    assert result_ingest["fill_ready"] is True

    contract = describe_form(final_database, "T2SCH88", "fr", target_manifest["edition"])
    fields = contract["semantic_fields"]
    assert len(fields) == 10
    assert all(field["description"].startswith(("Nom", "Numéro", "Fin", "Quel", "Combien", "Adresse"))
               for field in fields)
    values_by_key = {
        "business_number": "123456789RC0001", "corporation_name": "Société Exemple",
        "tax_year_end": "2025-12-31", "internet_revenue_percentage": "12.34",
        "income_earning_website_count": "7",
        **{f"website_address_{index}": f"https://exemple{index}.test" for index in range(1, 6)},
    }
    values = {field["field_id"]: values_by_key[field["printed_identifier"]] for field in fields}
    output_pdf = tmp_path / "schedule88-fr-filled.pdf"
    filled = fill_form(target_pdf, values, output_pdf, final_database,
                       "T2SCH88", target_manifest["edition"], "fr")
    assert filled["readback"] == values
    reread = read_form(output_pdf, final_database, "T2SCH88", target_manifest["edition"], "fr")
    assert {field["field_id"]: field["value"] for field in reread["fields"]} == values


def test_schedule301_unmapped_form_flows_through_generic_bilingual_review_pipeline(tmp_path):
    manifests = {}
    pinned_manifests = {}
    pdfs = {}
    for language in ("en", "fr"):
        directory = ROOT / "data/sources/t2-indexed/T2SCH301" / language
        manifest_path = next(directory.glob("*.manifest.json"))
        pinned_manifests[language] = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifests[language] = {
            key: value for key, value in pinned_manifests[language].items()
            if key not in {"xfa_field_mappings", "capability_scope", "mapping_review_evidence"}
        }
        pdfs[language] = manifest_path.with_name(
            manifest_path.name.removesuffix(".manifest.json") + ".pdf"
        )

    database = tmp_path / "schedule301-structure.sqlite"
    for language in ("en", "fr"):
        ingest_pdf(pdfs[language], manifests[language], database)
    proposals = {
        language: draft_xfa_mapping_proposal(database, manifests[language]["sha256"])
        for language in ("en", "fr")
    }
    assert all(proposal["counts"]["mapping_candidates"] == 10 for proposal in proposals.values())

    en_review = json.loads(
        (ROOT / "specs/evidence/t2sch301-xfa-review-en.json").read_text(encoding="utf-8")
    )
    en_decisions = en_review["decisions"]
    en_decisions_by_path = {item["template_path"]: item for item in en_decisions}
    assert set(en_decisions_by_path) == {item["template_path"] for item in proposals["en"]["mappings"]}
    for candidate in proposals["en"]["mappings"]:
        assert candidate["value_type_candidate"] == en_decisions_by_path[candidate["template_path"]]["value_type"]

    def run_cli(*args: str) -> None:
        completed = subprocess.run(
            [sys.executable, "-m", "cra_forms", *args],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        assert completed.returncode == 0, completed.stderr

    proposal_paths = {}
    for language in ("en", "fr"):
        proposal_paths[language] = tmp_path / f"{language}-proposal.json"
        proposal_paths[language].write_text(json.dumps(proposals[language]), encoding="utf-8")

    invalid_default_binding = [dict(decision) for decision in en_decisions]
    acroform_decision = next(item for item in invalid_default_binding
                             if item["binding_mode"] == "acroform_only")
    del acroform_decision["binding_mode"]
    with pytest.raises(ValueError, match="unique writable dataset path"):
        review_xfa_mapping_proposal(
            proposals["en"], "schedule301-review", invalid_default_binding,
        )
    en_review_path = tmp_path / "en-review.json"
    en_review_path.write_text(json.dumps(en_review), encoding="utf-8")
    en_fragment_path = tmp_path / "en-fragment.json"
    run_cli("review-xfa-mappings", "--proposal", str(proposal_paths["en"]),
            "--review", str(en_review_path), "--output", str(en_fragment_path))
    en_fragment = json.loads(en_fragment_path.read_text(encoding="utf-8"))
    assert en_fragment["approved_mapping_count"] == 10
    assert en_fragment["excluded_candidate_count"] == 0
    reviewed_en_manifest = {
        **manifests["en"], "xfa_field_mappings": en_fragment["xfa_field_mappings"],
    }
    assert en_fragment["xfa_field_mappings"] == pinned_manifests["en"]["xfa_field_mappings"]
    en_manifest_path = tmp_path / "reviewed-en.manifest.json"
    en_manifest_path.write_text(json.dumps(reviewed_en_manifest), encoding="utf-8")

    source_proposal_path = tmp_path / "reviewed-en-proposal.json"
    source_proposal_path.write_text(json.dumps(proposals["en"]), encoding="utf-8")
    reuse_path = tmp_path / "fr-reuse.json"
    run_cli("suggest-bilingual-xfa-reuse", "--source-manifest", str(en_manifest_path),
            "--source-proposal", str(source_proposal_path),
            "--target-proposal", str(proposal_paths["fr"]), "--output", str(reuse_path))
    reuse = json.loads(reuse_path.read_text(encoding="utf-8"))
    assert reuse["counts"] == {"mapping_suggestions": 10, "unresolved_candidates": 0}
    assert all(item["match_method"] == "exact_template_path" for item in reuse["suggestions"])

    fr_suggestions_by_path = {item["template_path"]: item for item in reuse["suggestions"]}
    fr_review_path = tmp_path / "fr-review.json"
    fr_review_evidence = json.loads(
        (ROOT / "specs/evidence/t2sch301-xfa-review-fr.json").read_text(encoding="utf-8")
    )
    fr_decisions = [item["review_decision_candidate"] for item in reuse["suggestions"]]
    assert fr_decisions == fr_review_evidence["mapping_decisions"]
    fr_review_path.write_text(json.dumps({
        "reviewer": fr_review_evidence["reviewer"],
        "decisions": fr_decisions,
    }), encoding="utf-8")
    fr_fragment_path = tmp_path / "fr-fragment.json"
    run_cli("review-xfa-mappings", "--proposal", str(proposal_paths["fr"]),
            "--review", str(fr_review_path), "--output", str(fr_fragment_path))
    fr_fragment = json.loads(fr_fragment_path.read_text(encoding="utf-8"))
    assert fr_fragment["approved_mapping_count"] == 10
    assert fr_fragment["excluded_candidate_count"] == 0
    assert fr_fragment["xfa_field_mappings"] == pinned_manifests["fr"]["xfa_field_mappings"]

    final_database = tmp_path / "schedule301-reviewed.sqlite"
    final_results = {}
    contracts = {}
    for language in ("en", "fr"):
        fragment = en_fragment if language == "en" else fr_fragment
        capability_scope = pinned_manifests[language]["capability_scope"]
        assert capability_scope["verification_mode"] == "catalog-evidence-v1"
        reviewed_manifest = {
            **manifests[language], "xfa_field_mappings": fragment["xfa_field_mappings"],
            "mapping_review_evidence": pinned_manifests[language]["mapping_review_evidence"],
            "capability_scope": capability_scope,
        }
        final_results[language] = ingest_pdf(pdfs[language], reviewed_manifest, final_database)
        contracts[language] = describe_form(
            final_database, "T2SCH301", language, manifests[language]["edition"],
        )
        assert len(contracts[language]["semantic_fields"]) == 10
        assert final_results[language]["read_ready"] is True
        assert final_results[language]["fill_ready"] is True
        assert contracts[language]["artifacts"][0]["read_status"] == "supported"
        assert contracts[language]["artifacts"][0]["fill_status"] == "supported"
        if language == "en":
            invalid_scope_manifest = dict(reviewed_manifest)
            invalid_scope_manifest["capability_scope"] = {
                **capability_scope, "excluded_widget_reasons": ["semantic_mapping_unreviewed"],
            }
            with pytest.raises(ValueError, match="catalog-evidence capability scope"):
                ingest_pdf(pdfs[language], invalid_scope_manifest, tmp_path / "invalid-scope.sqlite")
        assert {field["printed_identifier"] for field in contracts[language]["semantic_fields"]} == {
            "C", "subtotal_amount", "103", "120", "130", "140", "160",
            "business_number", "corporation_name", "tax_year_end",
        }
    assert final_results["en"]["has_xfa"] is True
    assert final_results["fr"]["has_xfa"] is True

    values_by_key = {
        "C": "10.00", "subtotal_amount": "3.00",
        "103": "100.00", "120": "15.00", "130": "1.00", "140": "2.00", "160": "18.00",
        "business_number": "123456789RC0001",
        "corporation_name": "Example Corporation",
        "tax_year_end": "2025-12-31",
    }
    for language in ("en", "fr"):
        fields = contracts[language]["semantic_fields"]
        values = {field["field_id"]: values_by_key[field["printed_identifier"]] for field in fields}
        output_pdf = tmp_path / f"schedule301-{language}-filled.pdf"
        filled = fill_form(pdfs[language], values, output_pdf, final_database,
                           "T2SCH301", manifests[language]["edition"], language)
        assert filled["readback"] == values
        reread = read_form(output_pdf, final_database, "T2SCH301",
                           manifests[language]["edition"], language)
        assert {field["field_id"]: field["value"] for field in reread["fields"]} == values
