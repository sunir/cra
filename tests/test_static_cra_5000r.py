from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

from cra_forms.ingest import ingest_pdf
from cra_forms.static_discovery import (
    EXTRACTOR_VERSION as STATIC_LAYOUT_EXTRACTOR_VERSION,
    discover_static_layout, persist_static_layout_discovery,
)


ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = ROOT / "data/sources/t1-national"
READ_RESULT_SCHEMA = json.loads(
    (ROOT / "specs/schemas/read-result.schema.json").read_text(encoding="utf-8")
)
FILL_RESULT_SCHEMA = json.loads(
    (ROOT / "specs/schemas/fill-result.schema.json").read_text(encoding="utf-8")
)


def _candidate_for_line(report, printed_identifier):
    suggestions = [
        suggestion for page in report["pages"]
        if page["page_index"] == 2
        for suggestion in page["identifier_cell_suggestions"]
        if suggestion["printed_identifier"] == printed_identifier
        and suggestion["pairing_status"] == "review_required"
    ]
    assert len(suggestions) == 1
    candidate_id = suggestions[0]["candidate_id"]
    for page in report["pages"]:
        for candidate in page["candidates"]:
            if candidate["candidate_id"] == candidate_id:
                return candidate
    raise AssertionError(f"suggestion references missing candidate for line {printed_identifier}")


def test_5000r_standard_print_generic_discovery_review_fill_read_bilingual(tmp_path, monkeypatch):
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database = tmp_path / "5000r-static.sqlite"
    lines = {
        "10100": (
            "Employment income (box 14 of all T4 slips)",
            "Revenus d'emploi (case 14 de tous les feuillets T4)",
        ),
        "10105": (
            "Tax-exempt income for emergency services volunteers",
            "Revenu exonéré d'impôt versé aux volontaires des services d'urgence",
        ),
        "10120": (
            "Commissions included on line 10100 (box 42 of all T4 slips)",
            "Commissions incluses à la ligne 10100 (case 42 de tous les feuillets T4)",
        ),
        "10130": (
            "Wage-loss replacement contributions",
            "Cotisations à un régime d'assurance-salaire",
        ),
        "10400": (
            "Other employment income",
            "Autres revenus d'emploi",
        ),
        "15000": (
            "Total income",
            "Revenu total",
        ),
    }
    intake_hashes = {}
    for language, suffix in (("en", "e"), ("fr", "f")):
        pdf = SOURCE_ROOT / f"5000-r-25{suffix}.pdf"
        manifest = json.loads(
            (SOURCE_ROOT / f"5000-r-25{suffix}.manifest.json").read_text(encoding="utf-8")
        )
        intake = subprocess.run(
            [sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(pdf),
             "--database", str(database), "--form-id", manifest["form_id"],
             "--title", manifest["title"], "--landing-url", manifest["landing_url"],
             "--language", language, "--include-static-layout"],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        assert intake.returncode == 0, intake.stderr
        intake_hashes[language] = json.loads(intake.stdout)["sha256"]
    pair_path = tmp_path / "5000-r-bilingual-pairs.json"
    paired = subprocess.run(
        [sys.executable, "-m", "cra_forms", "suggest-bilingual-static-pairs",
         "--database", str(database), "--english-sha256", intake_hashes["en"],
         "--french-sha256", intake_hashes["fr"], "--output", str(pair_path)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert paired.returncode == 0, paired.stderr
    draft_path = tmp_path / "5000-r-bilingual-draft.json"
    drafted = subprocess.run(
        [sys.executable, "-m", "cra_forms", "draft-bilingual-static-mappings",
         "--crosswalk", str(pair_path), "--english-edition", "5000-R-2025-standard-print",
         "--french-edition", "5000-R-2025-standard-print", "--identifier-kind", "line",
         "--output", str(draft_path)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert drafted.returncode == 0, drafted.stderr
    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    drafted_ids = {
        item["printed_identifier"] for item in draft["mapping_candidates"]
        if item["language"] == "en"
    }
    assert {"10100", "10105", "10120", "15000"} <= drafted_ids
    unresolved = {item["printed_identifier"]: item["status"] for item in draft["unresolved_pairs"]}
    assert unresolved["10400"] == "type_conflict_or_unknown"
    assert "10130" in drafted_ids
    for language in ("en", "fr"):
        line_10130 = next(
            item for item in draft["mapping_candidates"]
            if item["language"] == language and item["printed_identifier"] == "10130"
        )
        assert line_10130["value_type_candidate"] == "decimal"
    draft_by_key = {
        (item["language"], item["printed_identifier"]): item
        for item in draft["mapping_candidates"]
    }
    for language, suffix, description in (
        ("en", "e", 0),
        ("fr", "f", 1),
    ):
        pdf = SOURCE_ROOT / f"5000-r-25{suffix}.pdf"
        manifest = json.loads(
            (SOURCE_ROOT / f"5000-r-25{suffix}.manifest.json").read_text(encoding="utf-8")
        )
        report = discover_static_layout(pdf.read_bytes())
        assert report["candidate_count"] >= 250
        mappings = []
        field_ids = []
        input_values = {}
        for index, (printed_identifier, descriptions) in enumerate(lines.items()):
            candidate = _candidate_for_line(report, printed_identifier)
            identifier_hits = [item for item in candidate["printed_identifier_bboxes"]
                               if item["identifier"] == printed_identifier]
            assert identifier_hits
            assert min(item["bbox"][2] - item["bbox"][0] for item in identifier_hits) < 50
            draft_item = draft_by_key.get((language, printed_identifier))
            if draft_item:
                assert draft_item["candidate_id"] == candidate["candidate_id"]
                field_id = draft_item["field_id_candidate"]
                identifier_kind = draft_item["identifier_kind_candidate"]
                value_type = draft_item["value_type_candidate"]
            else:
                # The remaining unresolved type cue is assigned only in this
                # independently reviewed fixture, not by the auto-draft.
                assert printed_identifier == "10400"
                field_id = f"5000-R:5000-R-2025-standard-print:line:{printed_identifier}:0:decimal"
                identifier_kind, value_type = "line", "decimal"
            field_ids.append(field_id)
            input_values[field_id] = f"{123456 + index}.78"
            mappings.append({
                "candidate_id": candidate["candidate_id"],
                "field_id": field_id,
                "identifier_kind": identifier_kind,
                "printed_identifier": printed_identifier,
                "occurrence": 0,
                "value_type": value_type,
                "description": descriptions[description],
                "rationale": f"The CRA return labels this amount cell with line {printed_identifier}.",
            })
        mapping = {
            "schema_version": "1",
            "source_sha256": report["source_sha256"],
            "extractor_version": report["extractor_version"],
            "reviewer": "CRA 5000-R integration test",
            "mappings": mappings,
        }
        mapping_path = tmp_path / f"review-{language}.json"
        mapping_path.write_text(json.dumps(mapping, ensure_ascii=False), encoding="utf-8")
        ingested = subprocess.run(
            [sys.executable, "-m", "cra_forms", "ingest", "--manifest",
             str(SOURCE_ROOT / f"5000-r-25{suffix}.manifest.json"), "--pdf", str(pdf),
             "--database", str(database), "--static-mapping", str(mapping_path)],
            capture_output=True, text=True, check=False,
        )
        assert ingested.returncode == 0, ingested.stderr
        ingest_result = json.loads(ingested.stdout)
        assert ingest_result["static_layout"]["candidate_count"] == report["candidate_count"]
        assert ingest_result["reviewed_static_mapping"]["mapping_count"] == len(lines)
        described = subprocess.run(
            [sys.executable, "-m", "cra_forms", "describe", "--form", "5000-R",
             "--edition", "5000-R-2025-standard-print", "--language", language,
             "--database", str(database)],
            capture_output=True, text=True, check=False,
        )
        assert described.returncode == 0, described.stderr
        contract = json.loads(described.stdout)
        static_schema = contract["artifacts"][0]["fill_static_values_schema"]
        static_validator = Draft202012Validator(static_schema)
        assert set(static_schema["properties"]) == set(field_ids)
        assert static_validator.is_valid(input_values)
        assert not static_validator.is_valid({**input_values, "unreviewed": "1.00"})
        assert not static_validator.is_valid({field_ids[0]: "not-an-amount"})
        with sqlite3.connect(database) as db:
            fields = db.execute(
                "SELECT label_x0,label_y0,label_x1,label_y1,evidence_json "
                "FROM static_field_candidates WHERE sha256=? AND field_id IN (" +
                ",".join("?" for _ in field_ids) + ")",
                [report["source_sha256"], *field_ids],
            ).fetchall()
            assert len(fields) == len(lines)
            assert all(field[2] - field[0] < 50 for field in fields)
            assert {json.loads(field[4])["anchor_text"] for field in fields} == set(lines)

        completed_pdf = tmp_path / f"5000-r-{language}-completed.pdf"
        values_path = tmp_path / f"values-{language}.json"
        values_path.write_text(json.dumps(input_values), encoding="utf-8")
        fill = subprocess.run(
            [sys.executable, "-m", "cra_forms", "fill-static",
             "--template", str(pdf), "--values", str(values_path),
             "--output", str(completed_pdf), "--form", "5000-R",
             "--edition", "5000-R-2025-standard-print", "--language", language,
             "--database", str(database)],
            capture_output=True, text=True, check=False,
        )
        assert fill.returncode == 0, fill.stderr
        fill_result = json.loads(fill.stdout)
        Draft202012Validator(FILL_RESULT_SCHEMA).validate(fill_result)
        assert {field["field_id"]: field["value"] for field in fill_result["fields"]} == input_values
        read = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read-static",
             "--pdf", str(completed_pdf), "--form", "5000-R",
             "--edition", "5000-R-2025-standard-print", "--language", language,
             "--database", str(database), *[arg for field_id in field_ids for arg in ("--field", field_id)]],
            capture_output=True, text=True, check=False,
        )
        assert read.returncode == 0, read.stderr
        result = json.loads(read.stdout)
        Draft202012Validator(READ_RESULT_SCHEMA).validate(result)
        assert {field["printed_identifier"] for field in result["fields"]} == set(lines)
        assert {field["field_id"]: field["value"] for field in result["fields"]} == input_values

        # Reingestion must rebuild every candidate with its own selected label
        # rectangle, then keep the generated PDF readable through that catalog.
        replay = subprocess.run(
            [sys.executable, "-m", "cra_forms", "ingest", "--manifest",
             str(SOURCE_ROOT / f"5000-r-25{suffix}.manifest.json"), "--pdf", str(pdf),
             "--database", str(database), "--static-mapping", str(mapping_path)],
            capture_output=True, text=True, check=False,
        )
        assert replay.returncode == 0, replay.stderr
        replayed_read = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read-static",
             "--pdf", str(completed_pdf), "--form", "5000-R",
             "--edition", "5000-R-2025-standard-print", "--language", language,
             "--database", str(database), *[arg for field_id in field_ids for arg in ("--field", field_id)]],
            capture_output=True, text=True, check=False,
        )
        assert replayed_read.returncode == 0, replayed_read.stderr
        replayed = json.loads(replayed_read.stdout)
        assert {field["field_id"]: field["value"] for field in replayed["fields"]} == input_values
        assert {field["printed_identifier"] for field in replayed["fields"]} == set(lines)


def test_5000r_accessible_crosswalk_expands_bilingual_reviewed_roundtrip(tmp_path, monkeypatch):
    # This pipeline is deterministic. Keep the real-PDF roundtrip independent
    # of whichever LLM credentials happen to be present in the developer shell.
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    database = tmp_path / "5000r-crosswalk.sqlite"
    reports = {}
    crosswalk_paths = {}
    source_pdfs = {}
    manifests = {}
    for language, suffix in (("en", "e"), ("fr", "f")):
        fill_pdf = SOURCE_ROOT / f"5000-r-fill-25{suffix}.pdf"
        fill_manifest = json.loads(
            (SOURCE_ROOT / f"5000-r-fill-25{suffix}.manifest.json").read_text(encoding="utf-8")
        )
        ingest_pdf(fill_pdf, fill_manifest, database)

        source_pdf = SOURCE_ROOT / f"5000-r-25{suffix}.pdf"
        manifest = json.loads(
            (SOURCE_ROOT / f"5000-r-25{suffix}.manifest.json").read_text(encoding="utf-8")
        )
        source_pdfs[language] = source_pdf
        manifests[language] = manifest
        ingest_pdf(source_pdf, manifest, database)
        report = discover_static_layout(source_pdf.read_bytes())
        assert report["extractor_version"] == STATIC_LAYOUT_EXTRACTOR_VERSION
        persist_static_layout_discovery(str(database), report)
        reports[language] = report
        crosswalk_path = tmp_path / f"crosswalk-{language}.json"
        crosswalk = subprocess.run(
            [sys.executable, "-m", "cra_forms", "suggest-static-crosswalk",
             "--source-sha256", report["source_sha256"],
             "--extractor-version", report["extractor_version"],
             "--database", str(database), "--output", str(crosswalk_path)],
            capture_output=True, text=True, check=False,
        )
        assert crosswalk.returncode == 0, crosswalk.stderr
        crosswalk_paths[language] = crosswalk_path

    eligible_identifiers = {}
    crosswalks = {}
    for language in ("en", "fr"):
        crosswalk = json.loads(crosswalk_paths[language].read_text(encoding="utf-8"))
        crosswalks[language] = crosswalk
        eligible_identifiers[language] = {
            item["printed_identifier"] for item in crosswalk["suggestions"]
            if item["crosswalk_status"] == "unique_identifier_match_requires_review"
        }
    bilingual_identifiers = sorted(eligible_identifiers["en"] & eligible_identifiers["fr"])
    # Keep ambiguous repeated line identifiers and type conflicts out of the
    # reviewable set. They remain visible in the crosswalk for manual review.
    assert len(bilingual_identifiers) == 95
    assert len(eligible_identifiers["en"]) == 114
    assert len(eligible_identifiers["fr"]) == 95
    for language, crosswalk in crosswalks.items():
        statuses = {
            (item["printed_identifier"], item["crosswalk_status"])
            for item in crosswalk["suggestions"]
        }
        assert ("11700", "ambiguous") in statuses
        assert ("25100", "type_conflict_requires_review") in statuses

    for language in ("en", "fr"):
        report = reports[language]
        selected_identifiers = sorted(eligible_identifiers[language])
        draft_path = tmp_path / f"mapping-draft-{language}.json"
        draft_args = [
            sys.executable, "-m", "cra_forms", "draft-static-mapping",
            "--crosswalk", str(crosswalk_paths[language]),
            "--reviewer", "Codex exact-ID crosswalk review",
            "--include-unknown-types",
            "--output", str(draft_path),
        ]
        for identifier in selected_identifiers:
            draft_args.extend(("--printed-identifier", identifier))
        drafted = subprocess.run(draft_args, capture_output=True, text=True, check=False)
        assert drafted.returncode == 0, drafted.stderr
        draft_summary = json.loads(drafted.stdout)
        mapping = json.loads(draft_path.read_text(encoding="utf-8"))
        assert draft_summary["mapping_count"] == len(selected_identifiers)
        assert all(item["value_type"] == "decimal" for item in mapping["mappings"])

        with sqlite3.connect(database) as db:
            assert db.execute(
                "SELECT count(*) FROM static_field_candidates WHERE sha256=?",
                (report["source_sha256"],),
            ).fetchone()[0] == 0
        mapping_path = tmp_path / f"mapping-review-{language}.json"
        mapping_path.write_text(json.dumps(mapping, ensure_ascii=False), encoding="utf-8")
        reviewed = subprocess.run(
            [sys.executable, "-m", "cra_forms", "review-static-layout",
             "--mapping", str(mapping_path), "--database", str(database)],
            capture_output=True, text=True, check=False,
        )
        assert reviewed.returncode == 0, reviewed.stderr
        assert json.loads(reviewed.stdout)["mapping_count"] == len(selected_identifiers)

        field_ids = [item["field_id"] for item in mapping["mappings"]]
        values = {field_id: f"{1000 + index}.25" for index, field_id in enumerate(field_ids)}
        values_path = tmp_path / f"values-{language}.json"
        values_path.write_text(json.dumps(values), encoding="utf-8")
        completed_pdf = tmp_path / f"completed-{language}.pdf"
        filled = subprocess.run(
            [sys.executable, "-m", "cra_forms", "fill-static",
             "--template", str(source_pdfs[language]), "--values", str(values_path),
             "--output", str(completed_pdf), "--form", "5000-R",
             "--edition", "5000-R-2025-standard-print", "--language", language,
             "--database", str(database)],
            capture_output=True, text=True, check=False,
        )
        assert filled.returncode == 0, filled.stderr
        assert {field["field_id"]: field["value"] for field in json.loads(filled.stdout)["fields"]} == values

        read_args = [
            sys.executable, "-m", "cra_forms", "read-static",
            "--pdf", str(completed_pdf), "--form", "5000-R",
            "--edition", "5000-R-2025-standard-print", "--language", language,
            "--database", str(database),
        ]
        for field_id in field_ids:
            read_args.extend(("--field", field_id))
        read = subprocess.run(read_args, capture_output=True, text=True, check=False)
        assert read.returncode == 0, read.stderr
        assert {field["field_id"]: field["value"] for field in json.loads(read.stdout)["fields"]} == values

        ingest_pdf(source_pdfs[language], manifests[language], database)
        replayed = subprocess.run(read_args, capture_output=True, text=True, check=False)
        assert replayed.returncode == 0, replayed.stderr
        assert {field["field_id"]: field["value"] for field in json.loads(replayed.stdout)["fields"]} == values

