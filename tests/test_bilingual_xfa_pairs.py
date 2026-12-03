"""Real bilingual T2 XFA pairing produces review drafts and executable candidates."""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

from jsonschema import Draft202012Validator

import pytest

from cra_forms.bilingual_xfa_pairs import (
    build_bilingual_xfa_fill_request, draft_bilingual_xfa_mappings,
    suggest_bilingual_xfa_pairs,
    persist_bilingual_xfa_mapping_draft,
)
from cra_forms.bilingual_xfa_pairs import _bilingual_xfa_path_key
from cra_forms.intake_coverage import intake_coverage_report
from cra_forms.bilingual_xfa_pairs import persist_bilingual_xfa_pair_report


ROOT = Path(__file__).parents[1]
T2_SOURCE = ROOT / "data/sources/t2"
T1_SOURCE = ROOT / "data/sources/t1-national"
T1_ONTARIO_SOURCE = ROOT / "data/sources/t1-ontario"


def test_bilingual_path_key_collapses_only_redundant_subform_and_cell_aliases():
    english = (
        "form1.Page3.AreaA_sf.AreaA_Frm_sf.AreaA_Frm_table1_sf."
        "AreaA_Frm_table1.AreaA_Frm_table1_row1.cell1"
    )
    french = (
        "form1.Page3.AreaA_sf.AreaA_Frm_sf.AreaA_Frm_table1."
        "AreaA_Frm_table1_row1.cellule1"
    )
    assert _bilingual_xfa_path_key(english) == _bilingual_xfa_path_key(french)
    assert _bilingual_xfa_path_key("form1.Table_sf.Other.Cell1") != \
        _bilingual_xfa_path_key("form1.Table.Other.Cellule1")


def test_t2sch8_pairs_unique_rate_table_rows_across_localized_wrapper_paths(tmp_path):
    source = ROOT / "data/sources/t2-schedules"
    database = tmp_path / "t2sch8-bilingual-generic.sqlite"
    hashes = {}
    for language, suffix in (("en", "e"), ("fr", "f")):
        pdf = source / f"t2sch8-fill-26{suffix}.pdf"
        result = json.loads(_cli(
            "intake-pdf", "--pdf", str(pdf), "--database", str(database),
            "--form-id", "T2SCH8", "--language", language,
        ).stdout)
        hashes[language] = result["sha256"]

    crosswalk_path = tmp_path / "t2sch8-bilingual-pairs.json"
    _cli(
        "suggest-bilingual-xfa-pairs", "--database", str(database),
        "--english-sha256", hashes["en"], "--french-sha256", hashes["fr"],
        "--output", str(crosswalk_path),
    )
    report = json.loads(crosswalk_path.read_text(encoding="utf-8"))
    rate_pairs = [
        item for item in report["pairs"]
        if item["pairing_basis"] == "unique_bilingual_table_row_suffix"
        and item["path_match_key"].startswith("p2_table_4.p2_table_row")
        and item["path_match_key"].endswith("cell18")
    ]
    assert len(rate_pairs) == 8
    assert all(item["pairing_status"] == "unique_xfa_component_alias_match_requires_review"
               for item in rate_pairs)
    assert all(item["review_status"] == "review_required"
               and item["semantic_equivalence_asserted"] is False
               for item in rate_pairs)
    assert all(item["english_candidate"]["value_type_candidate"] == "percentage"
               and item["french_candidate"]["value_type_candidate"] == "percentage"
               for item in rate_pairs)
    draft_path = tmp_path / "t2sch8-bilingual-draft.json"
    _cli(
        "draft-bilingual-xfa-mappings", "--crosswalk", str(crosswalk_path),
        "--edition", "T2SCH8-2026-fillable", "--identifier-kind", "line",
        "--database", str(database), "--output", str(draft_path),
    )
    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    rate_keys = {item["path_match_key"] for item in rate_pairs}
    rate_mappings = [
        item for item in draft["mapping_candidates"]
        if item["source_evidence"]["bilingual_pair_match_key"] in rate_keys
    ]
    assert len(rate_mappings) == 16
    assert draft["review_required"] is True
    assert draft["semantic_mapping_created"] is False
    assert draft["applicable_to_ingest"] is False
    for pair in rate_pairs:
        mappings = [
            item for item in rate_mappings
            if item["source_evidence"]["bilingual_pair_match_key"] == pair["path_match_key"]
        ]
        assert {item["language"] for item in mappings} == {"en", "fr"}
        assert len({item["field_id_candidate"] for item in mappings}) == 1
        assert all(item["value_type_candidate"] == "percentage" for item in mappings)
        assert all(item["description_candidate"].startswith((
            "CCA rate % (row ", "Taux de la DPA % (rangée ",
        )) for item in mappings)
        assert all(item["source_evidence"]["description_method"] == "xfa_table_column_header_v1"
                   for item in mappings)

    # Human review is the gate between generic candidates and a normalized,
    # executable catalog mapping. Approve these exact eight paired percentage
    # cells, then exercise them in both localized CRA PDFs.
    decisions = []
    for path_key in sorted(rate_keys):
        candidates = [item for item in rate_mappings
                      if item["source_evidence"]["bilingual_pair_match_key"] == path_key]
        row_number = int(path_key.rsplit("row", 1)[1].split(".", 1)[0])
        decisions.append({
            "field_id_candidate": candidates[0]["field_id_candidate"],
            "decision": "approve",
            "identifier_kind": "field_key",
            "semantic_key": f"cca_rate_row_{row_number}",
            "value_type": "percentage",
            "descriptions": {
                item["language"]: item["description_candidate"] for item in candidates
            },
        })
    review_path = tmp_path / "t2sch8-review.json"
    review_path.write_text(json.dumps({
        "reviewer": "pipeline-test",
        "decisions": decisions,
    }, ensure_ascii=False), encoding="utf-8")
    source_manifests = {
        language: source / f"t2sch8-fill-26{suffix}.manifest.json"
        for language, suffix in (("en", "e"), ("fr", "f"))
    }
    reviewed_dir = tmp_path / "t2sch8-reviewed"
    _cli(
        "review-bilingual-xfa-mappings", "--draft", str(draft_path),
        "--review", str(review_path), "--database", str(database),
        "--manifest-en", str(source_manifests["en"]),
        "--manifest-fr", str(source_manifests["fr"]),
        "--output-dir", str(reviewed_dir),
    )
    for language, suffix in (("en", "e"), ("fr", "f")):
        pdf = source / f"t2sch8-fill-26{suffix}.pdf"
        reviewed_manifest = reviewed_dir / f"{language}.reviewed.manifest.json"
        reviewed_data = json.loads(reviewed_manifest.read_text(encoding="utf-8"))
        reviewed_rates = {
            item["semantic_key"]: item
            for item in reviewed_data["xfa_field_mappings"]
            if item.get("semantic_key", "").startswith("cca_rate_row_")
        }
        assert len(reviewed_rates) == 8
        assert all(item["accessible_label"] == ("cell18" if language == "en" else "cellule18")
                   and item.get("pdf_field_name")
                   for item in reviewed_rates.values())
        if language == "en":
            tampered_manifest_data = deepcopy(reviewed_data)
            tampered_rates = {
                item["semantic_key"]: item
                for item in tampered_manifest_data["xfa_field_mappings"]
                if item.get("semantic_key", "").startswith("cca_rate_row_")
            }
            tampered_rates["cca_rate_row_1"]["pdf_field_name"] = tampered_rates[
                "cca_rate_row_2"
            ]["pdf_field_name"]
            tampered_manifest = tmp_path / "t2sch8-tampered-reviewed.manifest.json"
            tampered_manifest.write_text(
                json.dumps(tampered_manifest_data, ensure_ascii=False), encoding="utf-8",
            )
            tampered_catalog = tmp_path / "t2sch8-tampered.sqlite"
            _cli("ingest", "--manifest", str(tampered_manifest), "--pdf", str(pdf),
                 "--database", str(tampered_catalog))
            with sqlite3.connect(tampered_catalog) as db:
                assert db.execute(
                    "SELECT count(*) FROM semantic_fields WHERE field_id LIKE '%:cca_rate_row_%'"
                ).fetchone() == (0,)
        catalog = tmp_path / f"t2sch8-{language}.sqlite"
        _cli("ingest", "--manifest", str(reviewed_manifest), "--pdf", str(pdf),
             "--database", str(catalog))
        values = {
            f"T2SCH8:T2SCH8-2026-fillable:field_key:cca_rate_row_{row}:0:percentage":
            f"{row + 0.25:.2f}"
            for row in range(1, 9)
        }
        values_path = tmp_path / f"t2sch8-values-{language}.json"
        values_path.write_text(json.dumps(values), encoding="utf-8")
        output_pdf = tmp_path / f"t2sch8-filled-{language}.pdf"
        _cli(
            "fill", "--template", str(pdf), "--values", str(values_path),
            "--output", str(output_pdf), "--form", "T2SCH8",
            "--edition", "T2SCH8-2026-fillable", "--language", language,
            "--database", str(catalog),
        )
        for row, expected in enumerate(values.values(), start=1):
            field_id = f"T2SCH8:T2SCH8-2026-fillable:field_key:cca_rate_row_{row}:0:percentage"
            readback = json.loads(_cli(
                "read", "--pdf", str(output_pdf), "--database", str(catalog),
                "--field", field_id,
            ).stdout)
            assert readback["fields"][0]["value"] == expected
            assert readback["fields"][0]["description"] == reviewed_rates[
                f"cca_rate_row_{row}"
            ]["description"]
            assert readback["fields"][0]["evidence"][0]["bbox"]
        with sqlite3.connect(catalog) as db:
            assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def _cli(*arguments: str, check: bool = True):
    return subprocess.run(
        [sys.executable, "-m", "cra_forms", *arguments],
        cwd=ROOT, capture_output=True, text=True, check=check,
        env={key: value for key, value in os.environ.items()
             if key not in {"OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"}},
    )


def test_real_t1_schedule3_drafts_and_persists_bilingual_checkbox_group(tmp_path):
    database = tmp_path / "t1-s3-group-intake.sqlite"
    hashes = {}
    for language, suffix in (("en", "e"), ("fr", "f")):
        pdf = T1_ONTARIO_SOURCE / f"5000-s3-fill-25{suffix}.pdf"
        intake = json.loads(_cli(
            "intake-pdf", "--pdf", str(pdf), "--database", str(database),
            "--form-id", "5000-S3", "--language", language,
        ).stdout)
        hashes[language] = intake["sha256"]

    crosswalk = json.loads(_cli(
        "suggest-bilingual-xfa-pairs", "--database", str(database),
        "--english-sha256", hashes["en"], "--french-sha256", hashes["fr"],
    ).stdout)
    crosswalk_path = tmp_path / "t1-s3-group-crosswalk.json"
    crosswalk_path.write_text(json.dumps(crosswalk, ensure_ascii=False), encoding="utf-8")
    assert crosswalk["counts"]["repeated_checkbox_group_requires_review"] == 1
    group_pair = next(
        item for item in crosswalk["pairs"]
        if item["pairing_status"] == "repeated_checkbox_group_requires_review"
    )
    assert group_pair["path_match_key"] == "line:17906:repeated-checkbox-group"
    for language, candidate_key in (("en", "english_candidate"), ("fr", "french_candidate")):
        candidate = group_pair[candidate_key]
        assert candidate["value_type_candidate"] == "multi_enum"
        assert [item["option_value"] for item in candidate["options"]] == [
            str(index) for index in range(1, 10)
        ]
        assert len(candidate["group_instances"]) == 9
        assert [item["widget"]["field_name"].rsplit("[", 1)[-1]
                for item in candidate["group_instances"]] == [f"{index}]" for index in range(9)]

    draft_path = tmp_path / "t1-s3-group-draft.json"
    draft_command = _cli(
        "draft-bilingual-xfa-mappings", "--crosswalk", str(crosswalk_path),
        "--edition", "5000-S3-2025-Ontario", "--identifier-kind", "line",
        "--database", str(database), "--output", str(draft_path),
    )
    draft_command_result = json.loads(draft_command.stdout)
    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    group_mappings = [item for item in draft["mapping_candidates"]
                      if item["value_type_candidate"] == "multi_enum"]
    assert len(group_mappings) == 2
    assert {item["language"] for item in group_mappings} == {"en", "fr"}
    assert all(item["field_id_candidate"] ==
               "5000-S3:5000-S3-2025-Ontario:line:17906:0:multi_enum"
               for item in group_mappings)
    assert draft["applicable_to_ingest"] is False
    assert draft["semantic_mapping_created"] is False
    assert draft_command_result["persisted_proposal_set"]["proposal_candidate_count"] == 100
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        evidence_json = db.execute(
            "SELECT source_evidence_json FROM intake_semantic_proposal_localizations "
            "WHERE proposal_set_id=? AND language='en' AND field_id_candidate=?",
            (draft_command_result["persisted_proposal_set"]["proposal_set_id"],
             "5000-S3:5000-S3-2025-Ontario:line:17906:0:multi_enum"),
        ).fetchone()[0]
    assert len(json.loads(evidence_json)["group_instances"]) == 9

    tampered = deepcopy(draft)
    english_group = next(item for item in tampered["mapping_candidates"]
                         if item["language"] == "en"
                         and item["value_type_candidate"] == "multi_enum")
    english_group["source_evidence"]["group_instances"][0]["widget"]["field_name"] = "wrong-widget"
    with pytest.raises(ValueError, match="pinned PDF evidence"):
        persist_bilingual_xfa_mapping_draft(database, tampered)
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT count(*) FROM intake_semantic_proposal_sets").fetchone()[0] == 1


def test_real_t1_schedule3_repeated_checkbox_group_review_ingest_fill_readback(tmp_path):
    from pypdf import PdfReader

    database = tmp_path / "t1-s3-review-intake.sqlite"
    pdfs = {language: T1_ONTARIO_SOURCE / f"5000-s3-fill-25{suffix}.pdf"
            for language, suffix in (("en", "e"), ("fr", "f"))}
    manifests = {language: json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
                 for language, pdf in pdfs.items()}
    hashes = {}
    for language, pdf in pdfs.items():
        result = _cli("intake-pdf", "--pdf", str(pdf), "--database", str(database),
                      "--form-id", "5000-S3", "--language", language)
        hashes[language] = json.loads(result.stdout)["sha256"]

    crosswalk_path = tmp_path / "pairs.json"
    _cli("suggest-bilingual-xfa-pairs", "--database", str(database),
         "--english-sha256", hashes["en"], "--french-sha256", hashes["fr"],
         "--output", str(crosswalk_path))
    draft_path = tmp_path / "draft.json"
    _cli("draft-bilingual-xfa-mappings", "--crosswalk", str(crosswalk_path),
         "--edition", manifests["en"]["edition"], "--identifier-kind", "line",
         "--database", str(database), "--output", str(draft_path))
    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    groups = {item["language"]: item for item in draft["mapping_candidates"]
              if item["value_type_candidate"] == "multi_enum"}
    assert set(groups) == {"en", "fr"}
    decision = {
        "field_id_candidate": groups["en"]["field_id_candidate"],
        "decision": "approve", "identifier_kind": "line", "printed_identifier": "17906",
        "value_type": "multi_enum",
        "descriptions": {language: groups[language]["description_candidate"]
                         for language in ("en", "fr")},
        "option_mappings": {},
    }
    for language, candidate in groups.items():
        native_fields = PdfReader(str(pdfs[language]), strict=True).get_fields()
        labels, exports = [], []
        for option, instance in zip(candidate["source_evidence"]["options"],
                                    candidate["source_evidence"]["group_instances"], strict=True):
            labels.append(option["option_label"])
            field = native_fields[instance["widget"]["field_name"]]
            states = [str(state) for state in field["/_States_"]]
            on = [state.lstrip("/") for state in states if state != "/Off"]
            assert len(on) == 1 and "/Off" in states
            exports.append(on[0])
        decision["option_mappings"][language] = {
            "option_labels": labels, "pdf_export_values": exports,
        }
    review_path = tmp_path / "review.json"
    review_path.write_text(json.dumps({"reviewer": "pipeline-test", "decisions": [decision]},
                                      ensure_ascii=False), encoding="utf-8")
    reviewed_dir = tmp_path / "reviewed"
    result = json.loads(_cli(
        "review-bilingual-xfa-mappings", "--draft", str(draft_path), "--review", str(review_path),
        "--database", str(database),
        "--manifest-en", str(T1_ONTARIO_SOURCE / "5000-s3-fill-25e.manifest.json"),
        "--manifest-fr", str(T1_ONTARIO_SOURCE / "5000-s3-fill-25f.manifest.json"),
        "--output-dir", str(reviewed_dir),
    ).stdout)
    assert result["approved_repeated_checkbox_group_count"] == 1
    field_id = "5000-S3:5000-S3-2025-Ontario:line:17906:0:multi_enum"
    for language in ("en", "fr"):
        manifest_path = reviewed_dir / f"{language}.reviewed.manifest.json"
        reviewed_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        assert len(reviewed_manifest["xfa_repeated_checkbox_group_mappings"]) == 1
        group_mapping = reviewed_manifest["xfa_repeated_checkbox_group_mappings"][0]
        assert group_mapping["binding_mode"] == "acroform_only"
        assert "dataset_path" not in group_mapping
        if language == "en":
            tampered_manifest = deepcopy(reviewed_manifest)
            tampered_manifest["xfa_repeated_checkbox_group_mappings"][0]["options"][0][
                "pdf_export_value"
            ] = "forged-export"
            tampered_path = tmp_path / "tampered.manifest.json"
            tampered_path.write_text(json.dumps(tampered_manifest), encoding="utf-8")
            rejected = _cli(
                "ingest", "--manifest", str(tampered_path), "--pdf", str(pdfs[language]),
                "--database", str(tmp_path / "tampered.sqlite"), check=False,
            )
            assert rejected.returncode != 0
            assert "export differs from native PDF appearance" in (rejected.stdout + rejected.stderr)
        catalog_db = tmp_path / f"catalog-{language}.sqlite"
        _cli("ingest", "--manifest", str(manifest_path), "--pdf", str(pdfs[language]),
             "--database", str(catalog_db))
        blank = json.loads(_cli(
            "read", "--pdf", str(pdfs[language]), "--database", str(catalog_db),
            "--field", field_id,
        ).stdout)["fields"][0]
        assert blank["value"] == [] and blank["value_status"] == "blank"
        values_path = tmp_path / f"values-{language}.json"
        values_path.write_text(json.dumps({field_id: ["2", "5", "9"]}), encoding="utf-8")
        output_pdf = tmp_path / f"filled-{language}.pdf"
        _cli("fill", "--template", str(pdfs[language]), "--values", str(values_path),
             "--output", str(output_pdf), "--form", "5000-S3",
             "--edition", "5000-S3-2025-Ontario", "--language", language,
             "--database", str(catalog_db))
        readback = json.loads(_cli("read", "--pdf", str(output_pdf), "--database", str(catalog_db),
                                   "--field", field_id).stdout)
        field = readback["fields"][0]
        assert field["value"] == ["2", "5", "9"]
        assert len(field["evidence"]) == 9
        assert all(item["bbox"] for item in field["evidence"])
        filled_native = PdfReader(str(output_pdf), strict=True).get_fields()
        for option in group_mapping["options"]:
            expected_state = (
                f"/{option['pdf_export_value']}"
                if option["option_value"] in {"2", "5", "9"} else "/Off"
            )
            assert str(filled_native[option["pdf_field_path"]]["/V"]) == expected_state
        with sqlite3.connect(catalog_db) as db:
            assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_real_t2_schedule97_single_checkbox_group_review_ingest_fill_readback(tmp_path):
    """Exercise a generic, reviewed single-choice group spanning XFA paths/pages."""
    from pypdf import PdfReader

    source = ROOT / "data/sources/t2-schedules"
    database = tmp_path / "t2-s97-intake.sqlite"
    pdfs = {language: source / f"t2sch97-fill-21{suffix}.pdf"
            for language, suffix in (("en", "e"), ("fr", "f"))}
    manifests = {language: json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
                 for language, pdf in pdfs.items()}
    hashes = {}
    for language, pdf in pdfs.items():
        intake = json.loads(_cli(
            "intake-pdf", "--pdf", str(pdf), "--database", str(database),
            "--form-id", "T2SCH97", "--language", language,
        ).stdout)
        hashes[language] = intake["sha256"]

    crosswalk_path = tmp_path / "pairs.json"
    _cli("suggest-bilingual-xfa-pairs", "--database", str(database),
         "--english-sha256", hashes["en"], "--french-sha256", hashes["fr"],
         "--output", str(crosswalk_path))
    crosswalk = json.loads(crosswalk_path.read_text(encoding="utf-8"))
    pair = next(item for item in crosswalk["pairs"]
                if item["pairing_status"] == "repeated_checkbox_group_requires_review")
    assert pair["path_match_key"] == "line:300:repeated-checkbox-group"
    for language, candidate_key in (("en", "english_candidate"), ("fr", "french_candidate")):
        candidate = pair[candidate_key]
        assert candidate["value_type_candidate"] == "enum"
        assert [option["option_value"] for option in candidate["options"]] == [
            "01", "02", "03", "04", "06", "07", "08", "09", "10", "11", "12"
        ]

    draft_path = tmp_path / "draft.json"
    _cli("draft-bilingual-xfa-mappings", "--crosswalk", str(crosswalk_path),
         "--edition", manifests["en"]["edition"], "--identifier-kind", "line",
         "--database", str(database), "--output", str(draft_path))
    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    groups = {item["language"]: item for item in draft["mapping_candidates"]
              if item["value_type_candidate"] == "enum"}
    assert set(groups) == {"en", "fr"}
    field_id = groups["en"]["field_id_candidate"]
    assert field_id == "T2SCH97:T2SCH97-2021-fillable:line:300:0:enum"
    decision = {
        "field_id_candidate": field_id, "decision": "approve",
        "identifier_kind": "line", "printed_identifier": "300", "value_type": "enum",
        "descriptions": {language: groups[language]["description_candidate"]
                         for language in ("en", "fr")},
        "option_mappings": {},
    }
    for language, candidate in groups.items():
        fields = PdfReader(str(pdfs[language]), strict=True).get_fields()
        labels, exports = [], []
        for option, instance in zip(candidate["source_evidence"]["options"],
                                    candidate["source_evidence"]["group_instances"], strict=True):
            labels.append(option["option_label"])
            states = [str(state) for state in fields[instance["widget"]["field_name"]]["/_States_"]]
            on = [state.lstrip("/") for state in states if state != "/Off"]
            assert len(on) == 1 and "/Off" in states
            exports.append(on[0])
        decision["option_mappings"][language] = {
            "option_labels": labels, "pdf_export_values": exports,
        }
    review_path = tmp_path / "review.json"
    review_path.write_text(json.dumps({"reviewer": "pipeline-test", "decisions": [decision]},
                                      ensure_ascii=False), encoding="utf-8")
    reviewed_dir = tmp_path / "reviewed"
    result = json.loads(_cli(
        "review-bilingual-xfa-mappings", "--draft", str(draft_path), "--review", str(review_path),
        "--database", str(database),
        "--manifest-en", str(source / "t2sch97-fill-21e.manifest.json"),
        "--manifest-fr", str(source / "t2sch97-fill-21f.manifest.json"),
        "--output-dir", str(reviewed_dir),
    ).stdout)
    assert result["approved_repeated_checkbox_group_count"] == 1

    for language, selected in (("en", "06"), ("fr", "12")):
        manifest_path = reviewed_dir / f"{language}.reviewed.manifest.json"
        reviewed = json.loads(manifest_path.read_text(encoding="utf-8"))
        mapping = reviewed["xfa_repeated_checkbox_group_mappings"][0]
        assert mapping["value_type"] == "enum"
        assert mapping["binding_mode"] == "acroform_only"
        assert len(mapping["options"]) == 11
        if language == "en":
            tampered = deepcopy(reviewed)
            tampered["xfa_repeated_checkbox_group_mappings"][0]["options"][0][
                "pdf_export_value"
            ] = "forged-export"
            tampered_path = tmp_path / "tampered-t2-s97.manifest.json"
            tampered_path.write_text(json.dumps(tampered), encoding="utf-8")
            rejected = _cli(
                "ingest", "--manifest", str(tampered_path), "--pdf", str(pdfs[language]),
                "--database", str(tmp_path / "tampered-t2-s97.sqlite"), check=False,
            )
            assert rejected.returncode != 0
            assert "export differs from native PDF appearance" in (
                rejected.stdout + rejected.stderr
            )
        catalog_db = tmp_path / f"catalog-{language}.sqlite"
        _cli("ingest", "--manifest", str(manifest_path), "--pdf", str(pdfs[language]),
             "--database", str(catalog_db))
        values_path = tmp_path / f"values-{language}.json"
        values_path.write_text(json.dumps({field_id: selected}), encoding="utf-8")
        output_pdf = tmp_path / f"filled-{language}.pdf"
        _cli("fill", "--template", str(pdfs[language]), "--values", str(values_path),
             "--output", str(output_pdf), "--form", "T2SCH97",
             "--edition", manifests[language]["edition"], "--language", language,
             "--database", str(catalog_db))
        readback = json.loads(_cli("read", "--pdf", str(output_pdf), "--database", str(catalog_db),
                                   "--field", field_id).stdout)
        assert readback["fields"][0]["value"] == selected
        assert len(readback["fields"][0]["evidence"]) == 11
        assert all(item["bbox"] for item in readback["fields"][0]["evidence"])
        with sqlite3.connect(catalog_db) as db:
            assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_real_bilingual_t1_province_choice_list_pairs_and_roundtrips(tmp_path):
    database = tmp_path / "t1-bilingual-intake.sqlite"
    hashes = {}
    source_pdfs = {}
    for language, suffix in (("en", "e"), ("fr", "f")):
        pdf = T1_SOURCE / f"5000-r-fill-25{suffix}.pdf"
        source_pdfs[language] = pdf
        intake = _cli(
            "intake-pdf", "--pdf", str(pdf), "--database", str(database),
            "--form-id", "5000-R", "--language", language,
        )
        hashes[language] = json.loads(intake.stdout)["sha256"]

    crosswalk_path = tmp_path / "t1-xfa-pairs.json"
    paired = _cli(
        "suggest-bilingual-xfa-pairs", "--database", str(database),
        "--english-sha256", hashes["en"], "--french-sha256", hashes["fr"],
        "--output", str(crosswalk_path),
    )
    crosswalk = json.loads(paired.stdout)
    pair_schema = json.loads((ROOT / "cra_forms/schemas/bilingual-xfa-pairs.schema.json").read_text())
    Draft202012Validator(pair_schema).validate(crosswalk)
    province_pair = next(
        pair for pair in crosswalk["pairs"]
        if pair["english_candidate"]
        and ".Identification." in pair["english_candidate"]["template_path"]
        and pair["english_candidate"]["template_path"].endswith("Prov_DropDown")
    )
    assert province_pair["pairing_status"] == "unique_xfa_path_match_requires_review"
    assert province_pair["english_candidate"]["binding_status_candidate"] == "choice_list_candidate"
    assert province_pair["french_candidate"]["binding_status_candidate"] == "choice_list_candidate"
    assert crosswalk["semantic_mapping_created"] is False

    draft_path = tmp_path / "t1-xfa-draft.json"
    _cli(
        "draft-bilingual-xfa-mappings", "--crosswalk", str(crosswalk_path),
        "--edition", "5000-R-2025-select-provinces", "--identifier-kind", "line",
        "--database", str(database), "--output", str(draft_path),
    )
    draft = json.loads(draft_path.read_text())
    draft_schema = json.loads((ROOT / "cra_forms/schemas/bilingual-xfa-mapping-draft.schema.json").read_text())
    Draft202012Validator(draft_schema).validate(draft)
    province_fields = {
        item["language"]: item for item in draft["mapping_candidates"]
        if ".Identification." in item["source_evidence"]["template_path"]
        and item["source_evidence"]["template_path"].endswith("Prov_DropDown")
    }
    assert set(province_fields) == {"en", "fr"}
    assert province_fields["en"]["field_id_candidate"] == province_fields["fr"]["field_id_candidate"]
    assert province_fields["en"]["identifier_kind_candidate"] == "field_key"
    assert province_fields["en"]["source_evidence"]["binding_status_candidate"] == "choice_list_candidate"

    for language, value in (("en", "BC"), ("fr", "1")):
        values_path = tmp_path / f"province-values-{language}.json"
        values_path.write_text(json.dumps({province_fields[language]["field_id_candidate"]: value}))
        request_path = tmp_path / f"province-request-{language}.json"
        _cli(
            "build-bilingual-xfa-fill-request", "--draft", str(draft_path),
            "--language", language, "--values", str(values_path),
            "--output", str(request_path),
        )
        output = tmp_path / f"t1-filled-{language}.pdf"
        filled = _cli(
            "fill-intake", "--pdf", str(source_pdfs[language]),
            "--database", str(database), "--request", str(request_path),
            "--output", str(output),
        )
        assert json.loads(filled.stdout)["written"][0]["readback_value"] == value
        readback = _cli(
            "read-intake", "--pdf", str(output), "--database", str(database),
            "--template-sha256", hashes[language],
            "--field", province_fields[language]["candidate_id"],
        )
        assert json.loads(readback.stdout)["fields"][0]["value"] == value

    provinces = ["AB", "BC", "MB", "NB", "NL", "NT", "NS", "NU", "ON", "PE", "QC", "SK", "YT"]
    labels = ["", *provinces]
    review_path = tmp_path / "t1-province-review.json"
    review_path.write_text(json.dumps({
        "reviewer": "pipeline-test",
        "decisions": [{
            "field_id_candidate": province_fields["en"]["field_id_candidate"],
            "decision": "approve",
            "identifier_kind": "field_key",
            "semantic_key": "mailing_address_province",
            "value_type": "enum",
            "descriptions": {
                "en": "Province or territory for the mailing address",
                "fr": "Province ou territoire de l’adresse postale",
            },
            "option_mappings": {
                "en": {"option_labels": labels, "pdf_export_values": ["0", *provinces]},
                "fr": {
                    "option_labels": labels,
                    "pdf_export_values": ["13", *[str(i) for i in range(13)]],
                },
            },
        }],
    }, ensure_ascii=False), encoding="utf-8")
    reviewed_dir = tmp_path / "province-reviewed-manifests"
    review_result = json.loads(_cli(
        "review-bilingual-xfa-mappings", "--draft", str(draft_path),
        "--review", str(review_path), "--database", str(database),
        "--manifest-en", str(T1_SOURCE / "5000-r-fill-25e.manifest.json"),
        "--manifest-fr", str(T1_SOURCE / "5000-r-fill-25f.manifest.json"),
        "--output-dir", str(reviewed_dir),
    ).stdout)
    assert review_result["approved_field_count"] == 1
    assert review_result["approved_option_mapping_count"] == 1
    catalog_field_id = (
        "5000-R:5000-R-2025-select-provinces:field_key:mailing_address_province:0:enum"
    )
    for language, value in (("en", "BC"), ("fr", "1")):
        manifest_path = reviewed_dir / f"{language}.reviewed.manifest.json"
        reviewed_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        option_mapping = next(
            item for item in reviewed_manifest["xfa_option_mappings"]
            if item["template_path"].endswith("Identification.Prov_DropDown")
        )
        assert len(option_mapping["option_values"]) == 14
        assert len(option_mapping["native_pdf_options"]) == 14
        catalog_db = tmp_path / f"t1-province-catalog-{language}.sqlite"
        _cli("ingest", "--manifest", str(manifest_path), "--pdf", str(source_pdfs[language]),
             "--database", str(catalog_db))
        values_path = tmp_path / f"t1-province-catalog-values-{language}.json"
        values_path.write_text(json.dumps({catalog_field_id: value}), encoding="utf-8")
        output_pdf = tmp_path / f"t1-province-catalog-filled-{language}.pdf"
        _cli(
            "fill", "--template", str(source_pdfs[language]), "--values", str(values_path),
            "--output", str(output_pdf), "--form", "5000-R",
            "--edition", "5000-R-2025-select-provinces", "--language", language,
            "--database", str(catalog_db),
        )
        readback = json.loads(_cli(
            "read", "--pdf", str(output_pdf), "--database", str(catalog_db),
            "--field", catalog_field_id,
        ).stdout)
        assert readback["fields"][0]["value"] == value
        assert readback["fields"][0]["description"] == {
            "en": "Province or territory for the mailing address",
            "fr": "Province ou territoire de l’adresse postale",
        }[language]


@pytest.mark.parametrize("language", ("en", "fr"))
def test_real_bilingual_t2_xfa_pair_draft_and_runtime_roundtrip(tmp_path, language):
    database = tmp_path / "t2-bilingual-intake.sqlite"
    hashes = {}
    source_pdfs = {}
    for source_language, suffix in (("en", "e"), ("fr", "f")):
        pdf = T2_SOURCE / f"t2-fill-26{suffix}.pdf"
        source_pdfs[source_language] = pdf
        manifest = json.loads((T2_SOURCE / f"t2-fill-26{suffix}.manifest.json").read_text())
        intake = _cli(
            "intake-pdf", "--pdf", str(pdf), "--database", str(database),
            "--form-id", "T2", "--title", manifest["title"],
            "--landing-url", manifest["landing_url"], "--language", source_language,
        )
        hashes[source_language] = json.loads(intake.stdout)["sha256"]

    crosswalk_path = tmp_path / "xfa-pairs.json"
    crosswalk = _cli(
        "suggest-bilingual-xfa-pairs", "--database", str(database),
        "--english-sha256", hashes["en"], "--french-sha256", hashes["fr"],
        "--output", str(crosswalk_path),
    )
    report = json.loads(crosswalk.stdout)
    assert json.loads(crosswalk_path.read_text()) == report
    assert report["form_id"] == "T2"
    assert report["english_field_count"] == report["french_field_count"] == 382
    assert report["counts"]["unique_xfa_path_match_requires_review"] == 216
    assert report["counts"]["no_recognized_ui_control"] == 2
    assert report["counts"]["runtime_binding_unavailable"] == 118
    assert report["counts"]["path_printed_identifier_conflict"] == 1
    conflict = next(item for item in report["pairs"]
                    if item["path_match_key"].endswith("amount_313"))
    assert conflict["pairing_status"] == "path_printed_identifier_conflict"
    assert conflict["english_candidate"]["printed_identifier"] == "314"
    assert conflict["french_candidate"]["printed_identifier"] == "313"
    assert report["semantic_mapping_created"] is False
    unavailable_pair = next(
        pair for pair in report["pairs"]
        if pair["pairing_status"] == "runtime_binding_unavailable"
        and pair["english_candidate"] and pair["french_candidate"]
        and pair["english_candidate"]["printed_identifier"]
        == pair["french_candidate"]["printed_identifier"]
        and pair["english_candidate"]["printed_identifier"]
    )

    draft_path = tmp_path / "xfa-draft.json"
    drafted = _cli(
        "draft-bilingual-xfa-mappings", "--crosswalk", str(crosswalk_path),
        "--edition", "T2-2026", "--identifier-kind", "line", "--database", str(database),
        "--output", str(draft_path),
    )
    draft_summary = json.loads(drafted.stdout)
    draft = json.loads(draft_path.read_text())
    schema = json.loads((ROOT / "cra_forms/schemas/bilingual-xfa-mapping-draft.schema.json").read_text())
    Draft202012Validator(schema).validate(draft)
    assert draft_summary["applicable_to_ingest"] is False
    assert draft_summary["persisted_proposal_set"]["review_required"] is True
    assert draft_summary["persisted_proposal_set"]["semantic_mapping_created"] is False
    assert draft["semantic_mapping_created"] is False
    assert draft["mapping_candidate_count"] > 300
    assert all(item["review_status"] == "review_required" for item in draft["mapping_candidates"])
    drafted_conflict = next(item for item in draft["unresolved_pairs"]
                            if item["path_match_key"].endswith("amount_313"))
    assert drafted_conflict["printed_identifier_candidates"] == {"en": "314", "fr": "313"}
    unresolved_binding = next(
        item for item in draft["unresolved_pairs"]
        if item["path_match_key"] == unavailable_pair["path_match_key"]
    )
    assert unresolved_binding["status"] == "runtime_binding_unavailable"
    assert unresolved_binding["occurrence_candidate"] is not None
    for language in ("en", "fr"):
        business_number_parts = [
            item for item in draft["mapping_candidates"]
            if item["language"] == language and item["printed_identifier"] == "001"
        ]
        assert len(business_number_parts) == 2
        assert sorted(item["occurrence_candidate"] for item in business_number_parts) == [0, 1]
    text_field = next(
        item for item in draft["mapping_candidates"]
        if item["language"] == language and item["printed_identifier"] == "002"
        and item["source_evidence"]["template_path"].casefold().endswith("field_002_line1")
    )
    decimal_field = next(
        item for item in draft["mapping_candidates"]
        if item["language"] == language and item["printed_identifier"] == "300"
        and item["value_type_candidate"] == "decimal"
        and item["source_evidence"]["template_path"].casefold().endswith("amount_300")
    )
    choice_field = next(
        item for item in draft["mapping_candidates"]
        if item["language"] == language and item["printed_identifier"] == "010"
        and item["value_type_candidate"] == "boolean"
        and item["source_evidence"]["template_path"].casefold().endswith("radiobuttongroup_010")
    )
    assert text_field["value_type_candidate"] == "text"
    assert "T2-2026:line:002:" in text_field["field_id_candidate"]
    evidence = text_field["source_evidence"]
    assert evidence["source_sha256"] == hashes[language]
    assert evidence["template_path"]
    assert evidence["candidate_role"] == "xfa_ui_control_candidate"
    assert evidence["binding_status_candidate"] in {
        "candidate", "native_candidate", "shared_candidate", "choice_candidate",
    }
    assert evidence["widgets"]
    assert evidence["widgets"][0]["bbox_coordinate_space"] == "pymupdf_page_top_left_points"
    assert all(key in evidence["widgets"][0] for key in ("x0", "y0", "x1", "y1"))

    # Resolve a semantic proposal into the generic runtime's candidate-ID request.
    supplied_values_path = tmp_path / "supplied-values.json"
    values = {
        text_field["field_id_candidate"]: "Bilingual Pipeline Example Inc.",
        decimal_field["field_id_candidate"]: "1234.56",
        choice_field["field_id_candidate"]: "1",
    }
    supplied_values_path.write_text(json.dumps(values))
    request_path = tmp_path / "fill.json"
    request_result = _cli(
        "build-bilingual-xfa-fill-request", "--draft", str(draft_path),
        "--language", language, "--values", str(supplied_values_path),
        "--output", str(request_path),
    )
    request = json.loads(request_path.read_text())
    assert json.loads(request_result.stdout)["field_count"] == 3
    assert request["template_sha256"] == hashes[language]
    candidate_values = {
        text_field["candidate_id"]: "Bilingual Pipeline Example Inc.",
        decimal_field["candidate_id"]: "1234.56",
        choice_field["candidate_id"]: "1",
    }
    assert request["values"] == candidate_values
    candidate_ids = list(candidate_values)
    blank = _cli(
        "read-intake", "--pdf", str(source_pdfs[language]), "--database", str(database),
        "--template-sha256", hashes[language],
        *sum((["--field", candidate_id] for candidate_id in candidate_ids), []),
    )
    blank_fields = {item["candidate_id"]: item for item in json.loads(blank.stdout)["fields"]}
    assert set(blank_fields) == set(candidate_ids)
    assert all(item["value_status"] == "blank" and item["value"] is None
               for item in blank_fields.values())
    output_pdf = tmp_path / "filled-t2.pdf"
    filled = _cli(
        "fill-intake", "--pdf", str(source_pdfs[language]), "--database", str(database),
        "--request", str(request_path), "--output", str(output_pdf),
    )
    fill_result = json.loads(filled.stdout)
    written = {item["candidate_id"]: item["readback_value"] for item in fill_result["written"]}
    assert written == candidate_values
    read = _cli(
        "read-intake", "--pdf", str(output_pdf), "--database", str(database),
        "--template-sha256", hashes[language],
        *sum((["--field", candidate_id] for candidate_id in candidate_ids), []),
    )
    read_result = json.loads(read.stdout)
    read_fields = {item["candidate_id"]: item for item in read_result["fields"]}
    assert {candidate_id: item["value"] for candidate_id, item in read_fields.items()} == candidate_values
    assert all(item["value_status"] == "present" for item in read_fields.values())
    assert read_result["semantic_mapping_status"] == "review_required"

    # Exercise the alternate radio state independently, including its native PDF mapping.
    no_values_path = tmp_path / "fill-no-values.json"
    no_values_path.write_text(json.dumps({choice_field["field_id_candidate"]: "2"}))
    no_request_path = tmp_path / "fill-no.json"
    _cli(
        "build-bilingual-xfa-fill-request", "--draft", str(draft_path),
        "--language", language, "--values", str(no_values_path),
        "--output", str(no_request_path),
    )
    no_output_pdf = tmp_path / "filled-t2-no.pdf"
    _cli(
        "fill-intake", "--pdf", str(source_pdfs[language]), "--database", str(database),
        "--request", str(no_request_path), "--output", str(no_output_pdf),
    )
    no_read = _cli(
        "read-intake", "--pdf", str(no_output_pdf), "--database", str(database),
        "--template-sha256", hashes[language], "--field", choice_field["candidate_id"],
    )
    no_field = json.loads(no_read.stdout)["fields"][0]
    assert no_field["value"] == "2"
    assert no_field["value_status"] == "present"


@pytest.mark.parametrize("language", ("en", "fr"))
def test_generic_bilingual_pipeline_reads_and_fills_t2_schedule1(tmp_path, language):
    source_root = ROOT / "data/sources/t2-schedules"
    source_pdfs = {"en": source_root / "t2sch1-fill-25e.pdf",
                   "fr": source_root / "t2sch1-fill-25f.pdf"}
    database = tmp_path / f"t2sch1-generic-{language}.sqlite"
    hashes = {}
    for source_language, source_suffix in (("en", "25e"), ("fr", "25f")):
        pdf = source_pdfs[source_language]
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text())
        intake = _cli(
            "intake-pdf", "--pdf", str(pdf), "--database", str(database),
            "--form-id", manifest["form_id"], "--title", manifest["title"],
            "--landing-url", manifest["landing_url"], "--language", source_language,
        )
        hashes[source_language] = json.loads(intake.stdout)["sha256"]
        assert hashes[source_language] == manifest["sha256"]

    crosswalk_path = tmp_path / "t2sch1-xfa-pairs.json"
    _cli(
        "suggest-bilingual-xfa-pairs", "--database", str(database),
        "--english-sha256", hashes["en"], "--french-sha256", hashes["fr"],
        "--output", str(crosswalk_path),
    )
    crosswalk = json.loads(crosswalk_path.read_text())
    assert crosswalk["form_id"] == "T2SCH1"
    assert crosswalk["counts"]["unique_xfa_path_match_requires_review"] == 127
    assert crosswalk["counts"]["unique_xfa_component_alias_match_requires_review"] == 16
    assert crosswalk["counts"]["unique_printed_identifier_match_requires_review"] == 2
    assert crosswalk["counts"]["missing_path_counterpart"] == 3
    fallback_pairs = [item for item in crosswalk["pairs"]
                      if item["pairing_basis"] == "unique_printed_identifier_and_type"]
    assert {item["english_candidate"]["printed_identifier"] for item in fallback_pairs} == {
        "226", "296",
    }
    assert all(item["english_candidate"]["template_path"]
               != item["french_candidate"]["template_path"] for item in fallback_pairs)
    alias_pairs = [item for item in crosswalk["pairs"]
                   if item["pairing_basis"] == "localized_xfa_component_alias"]
    assert len(alias_pairs) == 16
    assert all("cellule" in item["french_candidate"]["template_path"].casefold()
               and "cellule" not in item["english_candidate"]["template_path"].casefold()
               for item in alias_pairs)
    draft_path = tmp_path / "t2sch1-xfa-draft.json"
    manifest = json.loads(source_pdfs[language].with_suffix(".manifest.json").read_text())
    draft_result = _cli(
        "draft-bilingual-xfa-mappings", "--crosswalk", str(crosswalk_path),
        "--edition", manifest["edition"], "--database", str(database),
        "--output", str(draft_path),
    )
    draft = json.loads(draft_path.read_text())
    first_persisted_set = json.loads(draft_result.stdout)["persisted_proposal_set"]
    persisted_set = json.loads(
        _cli(
            "draft-bilingual-xfa-mappings", "--crosswalk", str(crosswalk_path),
            "--edition", manifest["edition"], "--database", str(database),
            "--output", str(tmp_path / "t2sch1-xfa-draft-replay.json"),
        ).stdout
    )["persisted_proposal_set"]
    assert persisted_set["proposal_set_id"] == first_persisted_set["proposal_set_id"]
    assert persisted_set["proposal_candidate_count"] * 2 == len(draft["mapping_candidates"])
    assert persisted_set["localized_candidate_count"] == len(draft["mapping_candidates"])
    with sqlite3.connect(database) as db:
        rows = db.execute(
            "SELECT p.printed_identifier,p.value_type_candidate,l.language,l.description_candidate,"
            "l.sha256,l.source_evidence_json FROM intake_semantic_proposals p "
            "JOIN intake_semantic_proposal_localizations l USING(proposal_set_id,field_id_candidate) "
            "WHERE p.proposal_set_id=? AND p.printed_identifier='101'",
            (persisted_set["proposal_set_id"],),
        ).fetchall()
    assert len(rows) == 2
    assert {row[2] for row in rows} == {"en", "fr"}
    assert all(row[1] == "decimal" and row[3] for row in rows)
    evidence = [json.loads(row[5]) for row in rows]
    assert all(item["widgets"] for item in evidence)
    assert all(item["widgets"][0]["bbox_coordinate_space"] == "pymupdf_page_top_left_points"
               for item in evidence)
    assert {row[4] for row in rows} == {hashes["en"], hashes["fr"]}
    tampered = deepcopy(draft)
    target = next(item for item in tampered["mapping_candidates"]
                  if item["printed_identifier"] == "101")
    target["source_evidence"]["template_path"] = "forged/path"
    with pytest.raises(ValueError, match="does not match its source XFA field"):
        persist_bilingual_xfa_mapping_draft(database, tampered)
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    coverage = intake_coverage_report(database)
    assert coverage["bilingual_mapping_proposals"] == {
        "set_count": 1, "proposal_record_count": 145, "localized_record_count": 290,
        "by_review_status": {"review_required": 145}, "sets_by_form": {"T2SCH1": 1},
        "semantic_mapping_created_set_count": 0, "applicable_set_count": 0,
    }
    field = next(
        candidate for candidate in draft["mapping_candidates"]
        if candidate["language"] == language and candidate["printed_identifier"] == "101"
        and candidate["value_type_candidate"] == "decimal"
    )
    assert field["source_evidence"]["source_sha256"] == hashes[language]
    assert field["source_evidence"]["binding_status_candidate"] == "native_candidate"
    language_candidates = [item for item in draft["mapping_candidates"]
                           if item["language"] == language]
    assert len(language_candidates) == 145
    assert {"226", "296"} <= {item["printed_identifier"] for item in language_candidates}
    assert {item["value_type_candidate"] for item in language_candidates} == {
        "date", "decimal", "identifier", "text",
    }
    business_numbers = [item for item in language_candidates
                        if item["value_type_candidate"] == "identifier"]
    assert len(business_numbers) == 1
    assert business_numbers[0]["printed_identifier"] is None
    assert business_numbers[0]["field_key_candidate"]
    field_key_candidates = [item for item in language_candidates
                            if item["printed_identifier"] is None]
    assert len(field_key_candidates) == 19
    assert {item["identifier_kind_candidate"] for item in field_key_candidates} == {"field_key"}
    assert all(item["field_key_candidate"] and item["field_id_candidate"].startswith(
        "T2SCH1:T2SCH1-2025-fillable:field_key:") for item in field_key_candidates)
    candidate_values = {}
    for item in language_candidates:
        if item["value_type_candidate"] == "date":
            value = "2025-12-31"
        elif item["value_type_candidate"] == "decimal":
            value = "1234.56"
        elif item["value_type_candidate"] == "identifier":
            value = "012345678AB0001"
        elif item["source_evidence"]["template_path"].casefold().endswith(".bn"):
            value = "123456789RC0001"
        elif item["source_evidence"]["template_path"].casefold().endswith(".corp_name"):
            value = "Example Corp"
        else:
            value = "Adjustment"
        candidate_values[item["candidate_id"]] = value
    supplied_values = tmp_path / "t2sch1-values.json"
    supplied_values.write_text(json.dumps({
        item["field_id_candidate"]: candidate_values[item["candidate_id"]]
        for item in language_candidates
    }))
    request_path = tmp_path / "t2sch1-fill-request.json"
    _cli(
        "build-bilingual-xfa-fill-request", "--draft", str(draft_path),
        "--language", language, "--values", str(supplied_values),
        "--output", str(request_path),
    )

    blank = _cli(
        "read-intake", "--pdf", str(source_pdfs[language]), "--database", str(database),
        "--template-sha256", hashes[language],
        *sum((["--field", candidate_id] for candidate_id in candidate_values), []),
    )
    blank_fields = json.loads(blank.stdout)["fields"]
    assert len(blank_fields) == len(candidate_values)
    assert all(item["value_status"] == "blank" and item["value"] is None
               for item in blank_fields)
    output_pdf = tmp_path / f"t2sch1-filled-{language}.pdf"
    filled = _cli(
        "fill-intake", "--pdf", str(source_pdfs[language]), "--database", str(database),
        "--request", str(request_path), "--output", str(output_pdf),
    )
    filled_fields = json.loads(filled.stdout)["written"]
    assert len(filled_fields) == len(candidate_values)
    assert {item["candidate_id"]: item["readback_value"] for item in filled_fields} == candidate_values
    populated = _cli(
        "read-intake", "--pdf", str(output_pdf), "--database", str(database),
        "--template-sha256", hashes[language],
        *sum((["--field", candidate_id] for candidate_id in candidate_values), []),
    )
    populated_fields = json.loads(populated.stdout)["fields"]
    assert len(populated_fields) == len(candidate_values)
    assert {item["candidate_id"]: item["value"] for item in populated_fields} == candidate_values
    assert all(item["value_status"] == "present" and item["evidence"][0]["bbox"]
               for item in populated_fields)


def test_manifest_free_t2_schedule49_builds_persisted_bilingual_fill_proposals(tmp_path):
    """A new bilingual CRA PDF flows from generic intake into reviewable SQLite proposals and back."""
    database = tmp_path / "t2sch49-generic-bilingual.sqlite"
    source_root = ROOT / "data/sources/t2-indexed/T2SCH49"
    hashes = {}
    pdfs = {}
    manifests = {}
    structural_manifests = {}
    for language in ("en", "fr"):
        source_dir = source_root / language
        manifest_path = next(source_dir.glob("*.manifest.json"))
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        pdf = Path(str(manifest_path).replace(".manifest.json", ".pdf"))
        result = json.loads(_cli(
            "intake-pdf", "--pdf", str(pdf), "--database", str(database),
            "--form-id", "T2SCH49", "--language", language,
        ).stdout)
        assert result["sha256"] == manifest["sha256"]
        assert result["intake_status"] == "review_required"
        hashes[language] = result["sha256"]
        pdfs[language] = pdf
        manifests[language] = manifest
        structural_manifest = {
            key: value for key, value in manifest.items()
            if key not in {"xfa_field_mappings", "mapping_review_evidence", "capability_scope"}
        }
        structural_manifest_path = tmp_path / f"{language}.structural.manifest.json"
        structural_manifest_path.write_text(
            json.dumps(structural_manifest, ensure_ascii=False, indent=2), encoding="utf-8",
        )
        structural_manifests[language] = structural_manifest_path

    crosswalk_path = tmp_path / "t2sch49-xfa-pairs.json"
    _cli(
        "suggest-bilingual-xfa-pairs", "--database", str(database),
        "--english-sha256", hashes["en"], "--french-sha256", hashes["fr"],
        "--output", str(crosswalk_path),
    )
    crosswalk = json.loads(crosswalk_path.read_text(encoding="utf-8"))
    pair_schema = json.loads(
        (ROOT / "cra_forms/schemas/bilingual-xfa-pairs.schema.json").read_text()
    )
    Draft202012Validator(pair_schema).validate(crosswalk)
    assert crosswalk["form_id"] == "T2SCH49"
    assert crosswalk["pair_count"] == 36
    assert crosswalk["counts"] == {
        "ambiguous_normalized_path": 0,
        "missing_path_counterpart": 10,
        "no_recognized_ui_control": 4,
        "path_printed_identifier_conflict": 0,
        "path_value_type_conflict": 0,
        "runtime_binding_unavailable": 2,
        "unique_printed_identifier_match_requires_review": 1,
        "unique_printed_option_identifier_match_requires_review": 0,
        "unique_xfa_component_alias_match_requires_review": 0,
        "unique_xfa_path_match_requires_review": 19,
        "repeated_checkbox_group_requires_review": 0,
    }
    assert crosswalk["semantic_mapping_created"] is False

    draft_path = tmp_path / "t2sch49-xfa-draft.json"
    draft_result = json.loads(_cli(
        "draft-bilingual-xfa-mappings", "--crosswalk", str(crosswalk_path),
        "--edition", manifests["en"]["edition"], "--database", str(database),
        "--output", str(draft_path),
    ).stdout)
    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    draft_schema = json.loads(
        (ROOT / "cra_forms/schemas/bilingual-xfa-mapping-draft.schema.json").read_text()
    )
    Draft202012Validator(draft_schema).validate(draft)
    assert draft_result["mapping_candidate_count"] == 40
    assert draft_result["unresolved_pair_count"] == 16
    proposal_set = draft_result["persisted_proposal_set"]
    assert proposal_set["proposal_candidate_count"] == 20
    assert proposal_set["localized_candidate_count"] == 40
    assert proposal_set["review_required"] is True
    assert proposal_set["semantic_mapping_created"] is False
    assert proposal_set["applicable_to_ingest"] is False
    assert all(candidate["review_status"] == "review_required"
               for candidate in draft["mapping_candidates"])

    line_495 = [candidate for candidate in draft["mapping_candidates"]
                if candidate["printed_identifier"] == "495"]
    assert {candidate["language"] for candidate in line_495} == {"en", "fr"}
    assert {candidate["value_type_candidate"] for candidate in line_495} == {"decimal"}
    assert {candidate["description_candidate"] for candidate in line_495} == {
        "Line 495. Amount A.", "Ligne 495. Montant A.",
    }
    assert all(candidate["source_evidence"]["widgets"]
               and candidate["source_evidence"]["widgets"][0]["bbox_coordinate_space"]
               == "pymupdf_page_top_left_points" for candidate in line_495)
    field_id = line_495[0]["field_id_candidate"]
    assert {candidate["field_id_candidate"] for candidate in line_495} == {field_id}

    for language in ("en", "fr"):
        candidate = next(item for item in line_495 if item["language"] == language)
        blank = json.loads(_cli(
            "read-intake", "--pdf", str(pdfs[language]), "--database", str(database),
            "--template-sha256", hashes[language], "--field", candidate["candidate_id"],
        ).stdout)
        assert blank["fields"][0]["value_status"] == "blank"

        supplied_values = tmp_path / f"t2sch49-values-{language}.json"
        supplied_values.write_text(json.dumps({field_id: "123.45"}), encoding="utf-8")
        request_path = tmp_path / f"t2sch49-fill-request-{language}.json"
        _cli(
            "build-bilingual-xfa-fill-request", "--draft", str(draft_path),
            "--language", language, "--values", str(supplied_values),
            "--output", str(request_path),
        )
        output_pdf = tmp_path / f"t2sch49-filled-{language}.pdf"
        filled = json.loads(_cli(
            "fill-intake", "--pdf", str(pdfs[language]), "--database", str(database),
            "--request", str(request_path), "--output", str(output_pdf),
        ).stdout)
        assert filled["written"][0]["readback_value"] == "123.45"
        readback = json.loads(_cli(
            "read-intake", "--pdf", str(output_pdf), "--database", str(database),
            "--template-sha256", hashes[language], "--field", candidate["candidate_id"],
        ).stdout)
        assert readback["fields"][0]["value"] == "123.45"
        assert readback["fields"][0]["evidence"][0]["bbox"]

    with sqlite3.connect(database) as db:
        rows = db.execute(
            "SELECT p.printed_identifier,p.value_type_candidate,l.language,"
            "l.description_candidate,l.sha256,l.review_status "
            "FROM intake_semantic_proposals p JOIN intake_semantic_proposal_localizations l "
            "USING(proposal_set_id,field_id_candidate) WHERE p.proposal_set_id=? "
            "AND p.printed_identifier='495'",
            (proposal_set["proposal_set_id"],),
        ).fetchall()
        assert len(rows) == 2
        assert {row[2] for row in rows} == {"en", "fr"}
        assert {row[4] for row in rows} == set(hashes.values())
        assert {row[5] for row in rows} == {"review_required"}
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    assert intake_coverage_report(database)["bilingual_mapping_proposals"] == {
        "set_count": 1, "proposal_record_count": 20, "localized_record_count": 40,
        "by_review_status": {"review_required": 20}, "sets_by_form": {"T2SCH49": 1},
        "semantic_mapping_created_set_count": 0, "applicable_set_count": 0,
    }


    # An explicit bilingual review turns only selected proposals into mappings
    # that the ordinary catalog ingester can consume; it does not promote the
    # whole artifact's read/fill capability.
    excluded_candidate = next(
        item for item in draft["mapping_candidates"]
        if item["field_id_candidate"] != field_id
    )
    review_path = tmp_path / "t2sch49-review.json"
    review_path.write_text(json.dumps({
        "reviewer": "pipeline-test",
        "decisions": [
            {"field_id_candidate": field_id, "decision": "approve",
             "identifier_kind": "line", "value_type": "decimal"},
            {"field_id_candidate": excluded_candidate["field_id_candidate"],
             "decision": "exclude", "rationale": "test explicit exclusion"},
        ],
    }), encoding="utf-8")
    reviewed_dir = tmp_path / "reviewed"
    reviewed = _cli(
        "review-bilingual-xfa-mappings", "--draft", str(draft_path),
        "--review", str(review_path), "--database", str(database),
        "--manifest-en", str(structural_manifests["en"]),
        "--manifest-fr", str(structural_manifests["fr"]),
        "--output-dir", str(reviewed_dir),
    )
    reviewed_summary = json.loads(reviewed.stdout)
    assert reviewed_summary["approved_field_count"] == 1
    assert reviewed_summary["excluded_field_count"] == 1
    assert reviewed_summary["unreviewed_field_count"] == 18
    assert reviewed_summary["applied_to_catalog"] is False
    assert reviewed_summary["capability_promoted"] is False
    review_result = json.loads((reviewed_dir / "review-result.json").read_text(encoding="utf-8"))
    review_schema = json.loads(
        (ROOT / "cra_forms/schemas/bilingual-xfa-review-result.schema.json").read_text()
    )
    Draft202012Validator(review_schema).validate(review_result)
    for language in ("en", "fr"):
        reviewed_manifest = json.loads(
            (reviewed_dir / f"{language}.reviewed.manifest.json").read_text(encoding="utf-8")
        )
        mapping = next(item for item in reviewed_manifest["xfa_field_mappings"]
                       if item.get("printed_identifier") == "495")
        assert mapping["value_type"] == "decimal"
        assert mapping["identifier_kind"] == "line"
        assert reviewed_manifest["mapping_review_evidence"]["reviewer"] == "pipeline-test"
        catalog_db = tmp_path / f"catalog-{language}.sqlite"
        _cli("ingest", "--manifest", str(reviewed_dir / f"{language}.reviewed.manifest.json"),
             "--pdf", str(pdfs[language]), "--database", str(catalog_db))
        with sqlite3.connect(catalog_db) as catalog:
            semantic = catalog.execute(
                "SELECT value_type, printed_identifier FROM semantic_fields "
                "WHERE form_id='T2SCH49' AND printed_identifier='495'"
            ).fetchall()
            assert semantic == [("decimal", "495")]
        catalog_values = tmp_path / f"catalog-values-{language}.json"
        catalog_values.write_text(json.dumps({field_id: "234.56"}), encoding="utf-8")
        catalog_output = tmp_path / f"catalog-filled-{language}.pdf"
        catalog_fill = _cli(
            "fill", "--template", str(pdfs[language]), "--values", str(catalog_values),
            "--output", str(catalog_output), "--form", "T2SCH49",
            "--edition", manifests[language]["edition"], "--language", language,
            "--database", str(catalog_db), check=False,
        )
        assert catalog_fill.returncode == 0, catalog_fill.stderr
        catalog_read = _cli(
            "read", "--pdf", str(catalog_output), "--database", str(catalog_db),
            "--field", field_id, check=False,
        )
        assert catalog_read.returncode == 0, catalog_read.stderr
        assert json.loads(catalog_read.stdout)["fields"][0]["value"] == "234.56"

    incompatible_review = json.loads(review_path.read_text(encoding="utf-8"))
    incompatible_review["decisions"][0]["value_type"] = "text"
    incompatible_review_path = tmp_path / "incompatible-review.json"
    incompatible_review_path.write_text(json.dumps(incompatible_review), encoding="utf-8")
    incompatible_dir = tmp_path / "incompatible-review-output"
    incompatible = _cli(
        "review-bilingual-xfa-mappings", "--draft", str(draft_path),
        "--review", str(incompatible_review_path), "--database", str(database),
        "--manifest-en", str(structural_manifests["en"]),
        "--manifest-fr", str(structural_manifests["fr"]),
        "--output-dir", str(incompatible_dir), check=False,
    )
    assert incompatible.returncode == 2
    assert not incompatible_dir.exists()

    altered_manifest = deepcopy(manifests["en"])
    altered_manifest["sha256"] = "0" * 64
    altered_path = tmp_path / "tampered-en.manifest.json"
    altered_path.write_text(json.dumps(altered_manifest), encoding="utf-8")
    rejected_dir = tmp_path / "rejected-review"
    rejected = _cli(
        "review-bilingual-xfa-mappings", "--draft", str(draft_path),
        "--review", str(review_path), "--database", str(database),
        "--manifest-en", str(altered_path),
        "--manifest-fr", str(structural_manifests["fr"]),
        "--output-dir", str(rejected_dir), check=False,
    )
    assert rejected.returncode == 2
    assert not rejected_dir.exists()


def test_manifest_free_t2_schedule524_options_pair_bilingually_by_printed_option_id(tmp_path):
    database = tmp_path / "t2sch524-xfa-pairs.sqlite"
    source_root = ROOT / "data/sources/t2-indexed/T2SCH524"
    hashes = {}
    for language in ("en", "fr"):
        pdf = next((source_root / language).glob("*.pdf"))
        intake = json.loads(_cli(
            "intake-pdf", "--pdf", str(pdf), "--database", str(database),
            "--form-id", "T2SCH524", "--language", language,
        ).stdout)
        hashes[language] = intake["sha256"]

    crosswalk = json.loads(_cli(
        "suggest-bilingual-xfa-pairs", "--database", str(database),
        "--english-sha256", hashes["en"], "--french-sha256", hashes["fr"],
    ).stdout)
    schema = json.loads(
        (ROOT / "cra_forms/schemas/bilingual-xfa-pairs.schema.json").read_text()
    )
    Draft202012Validator(schema).validate(crosswalk)
    persisted = persist_bilingual_xfa_pair_report(database, crosswalk)
    persisted_again = persist_bilingual_xfa_pair_report(database, crosswalk)
    assert persisted["pair_run_id"] == persisted_again["pair_run_id"]
    assert persisted["pair_count"] == crosswalk["pair_count"]
    assert persisted["review_required"] is True
    assert persisted["semantic_mapping_created"] is False
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT COUNT(*) FROM intake_bilingual_xfa_pair_runs"
        ).fetchone()[0] == 1
        stored_count = db.execute(
            "SELECT COUNT(*) FROM intake_bilingual_xfa_pairs WHERE pair_run_id=?",
            (persisted["pair_run_id"],),
        ).fetchone()[0]
        assert stored_count == crosswalk["pair_count"]
        stored_option_count = db.execute(
            "SELECT COUNT(*) FROM intake_bilingual_xfa_pairs "
            "WHERE pair_run_id=? AND pairing_status=?",
            (persisted["pair_run_id"], "unique_printed_option_identifier_match_requires_review"),
        ).fetchone()[0]
        assert stored_option_count == 21
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    option_pairs = [pair for pair in crosswalk["pairs"] if pair["pairing_status"] ==
                    "unique_printed_option_identifier_match_requires_review"]
    assert len(option_pairs) == 21
    assert crosswalk["counts"]["unique_printed_option_identifier_match_requires_review"] == 21
    assert crosswalk["counts"]["ambiguous_normalized_path"] == 0
    assert crosswalk["semantic_mapping_created"] is False
    assert all(pair["pairing_basis"] == "unique_printed_option_identifier_and_type"
               and pair["review_status"] == "review_required"
               and pair["semantic_equivalence_asserted"] is False
               for pair in option_pairs)
    english = {pair["english_candidate"]["printed_option_identifier"]: pair
               for pair in option_pairs}
    french = {pair["french_candidate"]["printed_option_identifier"]: pair
              for pair in option_pairs}
    assert set(english) == set(french)
    assert len(english) == 21
    assert {key: pair["english_candidate"]["value_type_candidate"]
            for key, pair in english.items()} == {
                key: pair["french_candidate"]["value_type_candidate"]
                for key, pair in french.items()
            }
    assert {pair["english_candidate"]["binding_status_candidate"]
            for pair in option_pairs} == {"duplicate_candidate"}
    assert {pair["french_candidate"]["binding_status_candidate"]
            for pair in option_pairs} == {"duplicate_candidate"}
    assert all(pair["english_candidate"]["accessible_label"]
               and pair["french_candidate"]["accessible_label"]
               and pair["english_candidate"]["widgets"]
               and pair["french_candidate"]["widgets"]
               for pair in option_pairs)

    crosswalk_path = tmp_path / "t2sch524-xfa-pairs.json"
    crosswalk_path.write_text(json.dumps(crosswalk, ensure_ascii=False), encoding="utf-8")
    draft_path = tmp_path / "t2sch524-xfa-draft.json"
    draft_result = json.loads(_cli(
        "draft-bilingual-xfa-mappings", "--crosswalk", str(crosswalk_path),
        "--edition", "T2SCH524-CRA-t2sch524-fill-08", "--database", str(database),
        "--output", str(draft_path),
    ).stdout)
    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    option_candidate_ids = {
        candidate["candidate_id"] for pair in option_pairs
        for candidate in (pair["english_candidate"], pair["french_candidate"])
    }
    assert draft_result["applicable_to_ingest"] is False
    assert draft["semantic_mapping_created"] is False
    assert draft["applicable_to_ingest"] is False
    assert option_candidate_ids.isdisjoint(
        candidate["candidate_id"] for candidate in draft["mapping_candidates"]
    )
    assert sum(item["status"] == "unique_printed_option_identifier_match_requires_review"
               for item in draft["unresolved_pairs"]) == 21

    # A duplicate option ID invalidates the whole component-level fallback;
    # no remaining controls are paired by a partial match.
    with sqlite3.connect(database) as db:
        db.execute(
            "UPDATE intake_field_candidates SET printed_option_identifier='03' "
            "WHERE sha256=? AND candidate_id='xfa:00006'",
            (hashes["fr"],),
        )
    drifted = json.loads(_cli(
        "suggest-bilingual-xfa-pairs", "--database", str(database),
        "--english-sha256", hashes["en"], "--french-sha256", hashes["fr"],
    ).stdout)
    assert drifted["counts"]["unique_printed_option_identifier_match_requires_review"] == 0
    assert drifted["counts"]["missing_path_counterpart"] >= 2


def test_manifest_free_t4_pairing_refines_numeric_identifiers_with_bilingual_labels(tmp_path):
    database = tmp_path / "t4-generic-bilingual.sqlite"
    source_root = ROOT / "data/sources/t4"
    hashes = {}
    pdfs = {}
    for language, suffix in (("en", "e"), ("fr", "f")):
        manifest_path = source_root / f"t4-fill-25{suffix}.manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        pdf = source_root / f"t4-fill-25{suffix}.pdf"
        result = json.loads(_cli(
            "intake-pdf", "--pdf", str(pdf), "--database", str(database),
            "--form-id", "T4", "--language", language,
        ).stdout)
        assert result["sha256"] == manifest["sha256"]
        assert result["intake_status"] == "review_required"
        hashes[language] = result["sha256"]
        pdfs[language] = pdf

    crosswalk_path = tmp_path / "t4-xfa-pairs.json"
    _cli(
        "suggest-bilingual-xfa-pairs", "--database", str(database),
        "--english-sha256", hashes["en"], "--french-sha256", hashes["fr"],
        "--output", str(crosswalk_path),
    )
    crosswalk = json.loads(crosswalk_path.read_text(encoding="utf-8"))
    Draft202012Validator(json.loads(
        (ROOT / "cra_forms/schemas/bilingual-xfa-pairs.schema.json").read_text()
    )).validate(crosswalk)
    assert crosswalk["pair_count"] == 85
    assert crosswalk["counts"]["unique_xfa_path_match_requires_review"] == 32
    assert crosswalk["counts"]["runtime_binding_unavailable"] == 50
    assert crosswalk["semantic_mapping_created"] is False

    draft_path = tmp_path / "t4-xfa-draft.json"
    draft_result = json.loads(_cli(
        "draft-bilingual-xfa-mappings", "--crosswalk", str(crosswalk_path),
        "--edition", "T4-2025", "--identifier-kind", "box",
        "--database", str(database), "--output", str(draft_path),
    ).stdout)
    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    Draft202012Validator(json.loads(
        (ROOT / "cra_forms/schemas/bilingual-xfa-mapping-draft.schema.json").read_text()
    )).validate(draft)
    assert draft_result["mapping_candidate_count"] == 64
    assert draft_result["unresolved_pair_count"] == 53
    assert draft_result["persisted_proposal_set"]["proposal_candidate_count"] == 32
    assert draft["semantic_mapping_created"] is False
    assert draft["applicable_to_ingest"] is False
    assert all(candidate["review_status"] == "review_required"
               for candidate in draft["mapping_candidates"])

    for box, expected_labels in {
        "50": ("registration number", "numéro d'agrément"),
        "54": ("account number", "numéro de compte"),
    }.items():
        candidates = [item for item in draft["mapping_candidates"]
                      if item["printed_identifier"] == box]
        assert {item["language"] for item in candidates} == {"en", "fr"}
        assert {item["value_type_candidate"] for item in candidates} == {"identifier"}
        assert all(item["source_evidence"]["value_type_method"]
                   == "bilingual_localized_identifier_label_cues_v1" for item in candidates)
        assert expected_labels[0] in next(
            item["description_candidate"].casefold() for item in candidates
            if item["language"] == "en"
        )
        assert expected_labels[1] in next(
            item["description_candidate"].casefold() for item in candidates
            if item["language"] == "fr"
        )

    income = [item for item in draft["mapping_candidates"]
              if item["printed_identifier"] == "14"]
    assert {item["value_type_candidate"] for item in income} == {"decimal"}
    assert {item["field_id_candidate"] for item in income} == {
        "T4:T4-2025:box:14:0:decimal",
    }
    for language in ("en", "fr"):
        candidate = next(item for item in income if item["language"] == language)
        blank = json.loads(_cli(
            "read-intake", "--pdf", str(pdfs[language]), "--database", str(database),
            "--template-sha256", hashes[language], "--field", candidate["candidate_id"],
        ).stdout)
        assert blank["fields"][0]["value_status"] == "blank"
        supplied = tmp_path / f"t4-values-{language}.json"
        supplied.write_text(json.dumps({candidate["field_id_candidate"]: "42000.00"}))
        request = tmp_path / f"t4-request-{language}.json"
        _cli(
            "build-bilingual-xfa-fill-request", "--draft", str(draft_path),
            "--language", language, "--values", str(supplied), "--output", str(request),
        )
        output_pdf = tmp_path / f"t4-filled-{language}.pdf"
        filled = json.loads(_cli(
            "fill-intake", "--pdf", str(pdfs[language]), "--database", str(database),
            "--request", str(request), "--output", str(output_pdf),
        ).stdout)
        assert filled["written"][0]["readback_value"] == "42000.00"
        readback = json.loads(_cli(
            "read-intake", "--pdf", str(output_pdf), "--database", str(database),
            "--template-sha256", hashes[language], "--field", candidate["candidate_id"],
        ).stdout)
        assert readback["fields"][0]["value"] == "42000.00"
        assert readback["fields"][0]["evidence"][0]["bbox"]

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    coverage = intake_coverage_report(database)["bilingual_mapping_proposals"]
    assert coverage["proposal_record_count"] == 32
    assert coverage["localized_record_count"] == 64
    assert coverage["semantic_mapping_created_set_count"] == 0
    assert coverage["applicable_set_count"] == 0


def test_manifest_free_t2sch11_review_supports_acroform_only_field_keys(tmp_path):
    database = tmp_path / "t2sch11-generic.sqlite"
    source_root = ROOT / "data/sources/t2-indexed/T2SCH11"
    hashes = {}
    pdfs = {}
    manifests = {}
    for language in ("en", "fr"):
        manifest_path = next((source_root / language).glob("*.manifest.json"))
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        pdf = manifest_path.with_suffix("").with_suffix(".pdf")
        intake = json.loads(_cli(
            "intake-pdf", "--pdf", str(pdf), "--database", str(database),
            "--form-id", "T2SCH11", "--language", language,
        ).stdout)
        assert intake["sha256"] == manifest["sha256"]
        hashes[language] = manifest["sha256"]
        pdfs[language] = pdf
        manifests[language] = manifest

    pairs_path = tmp_path / "t2sch11-pairs.json"
    _cli(
        "suggest-bilingual-xfa-pairs", "--database", str(database),
        "--english-sha256", hashes["en"], "--french-sha256", hashes["fr"],
        "--output", str(pairs_path),
    )
    draft_path = tmp_path / "t2sch11-draft.json"
    _cli(
        "draft-bilingual-xfa-mappings", "--crosswalk", str(pairs_path),
        "--edition", manifests["en"]["edition"], "--identifier-kind", "line",
        "--database", str(database), "--output", str(draft_path),
    )
    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    row_cells = [candidate for candidate in draft["mapping_candidates"]
                 if candidate["source_evidence"].get("template_path")
                 == "form1.Page1.Table.Row1.Cell1"]
    assert {candidate["language"] for candidate in row_cells} == {"en", "fr"}
    assert len({candidate["field_id_candidate"] for candidate in row_cells}) == 1
    native_labels = {
        candidate["language"]: candidate["source_evidence"]["accessible_label"]
        for candidate in row_cells
    }
    assert all(native_labels.values())
    field_id = row_cells[0]["field_id_candidate"]
    assert all(candidate["source_evidence"].get("binding_status_candidate") == "native_candidate"
               for candidate in row_cells)

    review_path = tmp_path / "t2sch11-review.json"
    review_path.write_text(json.dumps({
        "reviewer": "pipeline-test",
        "decisions": [{
            "field_id_candidate": field_id,
            "decision": "approve",
            "identifier_kind": "field_key",
            "semantic_key": "relationship_code_row_1",
            "value_type": "text",
            "descriptions": {
                "en": "Relationship code, row 1",
                "fr": "Code de relation, ligne 1",
            },
        }],
    }), encoding="utf-8")
    reviewed_dir = tmp_path / "reviewed"
    _cli(
        "review-bilingual-xfa-mappings", "--draft", str(draft_path),
        "--review", str(review_path), "--database", str(database),
        "--manifest-en", str(source_root / "en" / "T2SCH11-CRA-t2sch11-fill-00.manifest.json"),
        "--manifest-fr", str(source_root / "fr" / "T2SCH11-CRA-t2sch11-fill-00.manifest.json"),
        "--output-dir", str(reviewed_dir),
    )

    catalog_field_id = (
        "T2SCH11:T2SCH11-CRA-t2sch11-fill-00:field_key:relationship_code_row_1:0:text"
    )
    values_path = tmp_path / "t2sch11-values.json"
    values_path.write_text(json.dumps({catalog_field_id: "1"}), encoding="utf-8")
    for language in ("en", "fr"):
        manifest_path = reviewed_dir / f"{language}.reviewed.manifest.json"
        reviewed_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        mapping = next(item for item in reviewed_manifest["xfa_field_mappings"]
                       if item.get("semantic_key") == "relationship_code_row_1")
        assert mapping["accessible_label"] == native_labels[language]
        assert mapping["accessible_label"] != mapping["description"]
        assert mapping["binding_mode"] == "acroform_only"
        assert mapping["pdf_template_path"] == "form1.Page1.Table.Row1.Cell1"
        assert mapping["pdf_field_type"] == "/Tx"
        assert mapping["description"] == {
            "en": "Relationship code, row 1",
            "fr": "Code de relation, ligne 1",
        }[language]

        catalog_db = tmp_path / f"catalog-{language}.sqlite"
        _cli("ingest", "--manifest", str(manifest_path), "--pdf", str(pdfs[language]),
             "--database", str(catalog_db))
        output_pdf = tmp_path / f"t2sch11-filled-{language}.pdf"
        _cli(
            "fill", "--template", str(pdfs[language]), "--values", str(values_path),
            "--output", str(output_pdf), "--form", "T2SCH11",
            "--edition", manifests[language]["edition"], "--language", language,
            "--database", str(catalog_db),
        )
        readback = json.loads(_cli(
            "read", "--pdf", str(output_pdf), "--database", str(catalog_db),
            "--field", catalog_field_id,
        ).stdout)
        assert readback["fields"][0]["value"] == "1"
        assert readback["fields"][0]["description"] == mapping["description"]
        assert readback["fields"][0]["evidence"][0]["bbox"]
        with sqlite3.connect(catalog_db) as db:
            assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_manifest_free_t2sch74_review_roundtrips_boolean_radio_group(tmp_path):
    database = tmp_path / "t2sch74-generic.sqlite"
    source_root = ROOT / "data/sources/t2-indexed/T2SCH74"
    hashes = {}
    pdfs = {}
    manifests = {}
    for language in ("en", "fr"):
        manifest_path = next((source_root / language).glob("*.manifest.json"))
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        pdf = manifest_path.with_suffix("").with_suffix(".pdf")
        intake = json.loads(_cli(
            "intake-pdf", "--pdf", str(pdf), "--database", str(database),
            "--form-id", "T2SCH74", "--language", language,
        ).stdout)
        assert intake["sha256"] == manifest["sha256"]
        hashes[language] = manifest["sha256"]
        pdfs[language] = pdf
        manifests[language] = manifest

    pairs_path = tmp_path / "t2sch74-pairs.json"
    _cli(
        "suggest-bilingual-xfa-pairs", "--database", str(database),
        "--english-sha256", hashes["en"], "--french-sha256", hashes["fr"],
        "--output", str(pairs_path),
    )
    draft_path = tmp_path / "t2sch74-draft.json"
    _cli(
        "draft-bilingual-xfa-mappings", "--crosswalk", str(pairs_path),
        "--edition", manifests["en"]["edition"], "--identifier-kind", "line",
        "--database", str(database), "--output", str(draft_path),
    )
    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    candidates = [item for item in draft["mapping_candidates"]
                  if item.get("printed_identifier") == "102"]
    assert {item["language"] for item in candidates} == {"en", "fr"}
    field_id = candidates[0]["field_id_candidate"]
    assert {item["field_id_candidate"] for item in candidates} == {field_id}
    assert all(item["value_type_candidate"] == "boolean"
               and item["source_evidence"]["binding_status_candidate"] == "choice_candidate"
               and item["source_evidence"]["control_type"] == "exclusiveGroup"
               and len(item["source_evidence"]["widgets"]) == 2
               and [state["label"] for state in item["control_states_candidate"]]
               in (["Yes", "No"], ["Oui", "Non"])
               for item in candidates)

    review_path = tmp_path / "t2sch74-review.json"
    review_path.write_text(json.dumps({
        "reviewer": "pipeline-test",
        "decisions": [{
            "field_id_candidate": field_id,
            "decision": "approve",
            "identifier_kind": "line",
            "value_type": "boolean",
            "descriptions": {
                "en": "Final engineering designs submitted",
                "fr": "Plans d’ingénierie finaux soumis",
            },
        }],
    }, ensure_ascii=False), encoding="utf-8")
    reviewed_dir = tmp_path / "reviewed"
    review_summary = json.loads(_cli(
        "review-bilingual-xfa-mappings", "--draft", str(draft_path),
        "--review", str(review_path), "--database", str(database),
        "--manifest-en", str(source_root / "en" / "T2SCH74-CRA-t2sch74-fill-24.manifest.json"),
        "--manifest-fr", str(source_root / "fr" / "T2SCH74-CRA-t2sch74-fill-24.manifest.json"),
        "--output-dir", str(reviewed_dir),
    ).stdout)
    assert review_summary["approved_field_count"] == 1
    assert review_summary["capability_promoted"] is False

    catalog_field_id = "T2SCH74:T2SCH74-CRA-t2sch74-fill-24:line:102:0:boolean"
    for language in ("en", "fr"):
        manifest_path = reviewed_dir / f"{language}.reviewed.manifest.json"
        reviewed_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        mapping = next(item for item in reviewed_manifest["xfa_field_mappings"]
                       if item.get("printed_identifier") == "102")
        assert mapping["binding_mode"] == "xfa_dataset"
        assert mapping["pdf_field_type"] == "/Btn"
        assert mapping["description"] == {
            "en": "Final engineering designs submitted",
            "fr": "Plans d’ingénierie finaux soumis",
        }[language]
        catalog_db = tmp_path / f"catalog-{language}.sqlite"
        _cli("ingest", "--manifest", str(manifest_path), "--pdf", str(pdfs[language]),
             "--database", str(catalog_db))
        for expected in (True, False):
            values_path = tmp_path / f"t2sch74-values-{language}-{expected}.json"
            values_path.write_text(json.dumps({catalog_field_id: expected}), encoding="utf-8")
            output_pdf = tmp_path / f"t2sch74-filled-{language}-{expected}.pdf"
            _cli(
                "fill", "--template", str(pdfs[language]), "--values", str(values_path),
                "--output", str(output_pdf), "--form", "T2SCH74",
                "--edition", manifests[language]["edition"], "--language", language,
                "--database", str(catalog_db),
            )
            readback = json.loads(_cli(
                "read", "--pdf", str(output_pdf), "--database", str(catalog_db),
                "--field", catalog_field_id,
            ).stdout)
            field = readback["fields"][0]
            assert field["value"] is expected
            assert field["description"] == mapping["description"]
            assert len(field["evidence"]) == 2
            assert all(item["bbox"] for item in field["evidence"])
        with sqlite3.connect(catalog_db) as db:
            assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_xfa_draft_reserves_occurrence_for_type_conflict():
    def candidate(candidate_id: str, value_type: str) -> dict:
        intake_id = {
            "en-conflict": "xfa:00001", "fr-conflict": "xfa:00002",
            "en-value": "xfa:00003", "fr-value": "xfa:00004",
        }[candidate_id]
        return {
            "candidate_id": intake_id, "printed_identifier": "007",
            "value_type_candidate": value_type, "accessible_label": f"Line 007 {candidate_id}",
            "fill_instruction_candidate": None, "control_states": [],
            "candidate_role": "xfa_ui_control_candidate",
            "binding_status_candidate": "candidate",
        }

    crosswalk = {
        "operation": "suggest_bilingual_xfa_pairs", "form_id": "T2",
        "english_sha256": "a" * 64, "french_sha256": "b" * 64,
        "pairs": [
            {"path_match_key": "a.unresolved", "pairing_status": "path_value_type_conflict",
             "english_candidate": candidate("en-conflict", "decimal"),
             "french_candidate": candidate("fr-conflict", "text")},
            {"path_match_key": "b.accepted", "pairing_status": "unique_xfa_path_match_requires_review",
             "english_candidate": candidate("en-value", "decimal"),
             "french_candidate": candidate("fr-value", "decimal")},
        ],
    }
    result = draft_bilingual_xfa_mappings(crosswalk, "T2-test", "line")
    assert result["mapping_candidate_count"] == 2
    assert {item["occurrence_candidate"] for item in result["mapping_candidates"]} == {1}
    assert result["unresolved_pairs"][0]["occurrence_candidate"] == 0
    assert result["unresolved_pairs"][0]["printed_identifier_candidates"] == {"en": "007", "fr": "007"}
    field_id = result["mapping_candidates"][0]["field_id_candidate"]
    request = build_bilingual_xfa_fill_request(result, "en", {field_id: "12.50"})
    assert request == {
        "schema_version": "1", "template_sha256": "a" * 64,
        "values": {"xfa:00003": "12.50"},
    }
    try:
        build_bilingual_xfa_fill_request(result, "en", {"T2:line:999:0:decimal": "1"})
    except ValueError as exc:
        assert "not writable mapping candidates" in str(exc)
    else:
        raise AssertionError("unknown proposed field ID was accepted")
    altered = deepcopy(result)
    altered["applicable_to_ingest"] = True
    try:
        build_bilingual_xfa_fill_request(altered, "en", {field_id: "12.50"})
    except ValueError as exc:
        assert "review-required" in str(exc)
    else:
        raise AssertionError("an applicable mapping draft was accepted")
    altered = deepcopy(result)
    altered["mapping_candidates"][0]["source_evidence"]["source_sha256"] = "c" * 64
    try:
        build_bilingual_xfa_fill_request(altered, "en", {field_id: "12.50"})
    except ValueError as exc:
        assert "not pinned" in str(exc)
    else:
        raise AssertionError("source-hash-mismatched evidence was accepted")
    altered = deepcopy(result)
    altered["mapping_candidates"][0]["source_evidence"]["candidate_role"] = "xfa_no_recognized_ui_control"
    try:
        build_bilingual_xfa_fill_request(altered, "en", {field_id: "12.50"})
    except ValueError as exc:
        assert "no recognized XFA UI control" in str(exc)
    else:
        raise AssertionError("a non-interactive XFA candidate was accepted")


def test_xfa_no_ui_nodes_do_not_reserve_printed_identifier_occurrences():
    def candidate(candidate_id: str, role: str) -> dict:
        return {
            "candidate_id": candidate_id, "printed_identifier": "007",
            "value_type_candidate": "decimal", "accessible_label": f"Line 007 {candidate_id}",
            "fill_instruction_candidate": None, "control_states": [],
            "candidate_role": role,
        }

    crosswalk = {
        "operation": "suggest_bilingual_xfa_pairs", "form_id": "T2",
        "english_sha256": "a" * 64, "french_sha256": "b" * 64,
        "pairs": [
            {"path_match_key": "a.note", "pairing_status": "no_recognized_ui_control",
             "english_candidate": candidate("en-note", "xfa_no_recognized_ui_control"),
             "french_candidate": candidate("fr-note", "xfa_no_recognized_ui_control")},
            {"path_match_key": "b.value", "pairing_status": "unique_xfa_path_match_requires_review",
             "english_candidate": candidate("en-value", "xfa_ui_control_candidate"),
             "french_candidate": candidate("fr-value", "xfa_ui_control_candidate")},
        ],
    }
    result = draft_bilingual_xfa_mappings(crosswalk, "T2-test", "line")
    assert result["mapping_candidate_count"] == 2
    assert {item["occurrence_candidate"] for item in result["mapping_candidates"]} == {0}
    assert result["unresolved_pairs"][0]["status"] == "no_recognized_ui_control"
    assert result["unresolved_pairs"][0]["occurrence_candidate"] is None
