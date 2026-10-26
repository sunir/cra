"""Bilingual T2SCH3 source ingestion and verified yes/no radio slice."""

import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.package_runtime import fill_package
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]
SCHEDULES = ROOT / "data/sources/t2-schedules"


def test_t2sch3_line_100_yes_no_group_roundtrips_and_resolves_from_return(tmp_path):
    expected_counts = {
        "en": (261, 164, 170),
        "fr": (260, 164, 170),
    }
    for language, suffix in (("en", "25e"), ("fr", "25f")):
        return_suffix = "e" if language == "en" else "f"
        return_pdf = ROOT / f"data/sources/t2/t2-fill-26{return_suffix}.pdf"
        return_manifest = json.loads(return_pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        pdf = SCHEDULES / f"t2sch3-fill-{suffix}.pdf"
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        database = tmp_path / f"t2sch3-{language}.sqlite"
        return_result = ingest_pdf(return_pdf, return_manifest, database)
        result = ingest_pdf(pdf, manifest, database)
        assert (result["field_count"], result["widget_count"], result["xfa_field_count"]) == expected_counts[language]
        assert result["read_ready"] is True and result["fill_ready"] is True

        contract = describe_form(database, "T2SCH3", language, manifest["edition"])
        assert contract["localization"]["title"] == manifest["title"]
        assert contract["localization"]["purpose"] == manifest["purpose"]
        localization_sources = {
            item["metadata_key"]: item for item in contract["localization_sources"]
        }
        for source in manifest["localization_sources"]:
            assert localization_sources[source["metadata_key"]]["source_url"] == source["source_url"]
            assert localization_sources[source["metadata_key"]]["source_sha256"] == source["source_sha256"]
            assert localization_sources[source["metadata_key"]]["source_text"] == source["source_text"]
        assert contract["artifacts"][0]["read_status"] == "supported"
        assert contract["artifacts"][0]["fill_status"] == "supported"
        coverage = contract["artifacts"][0]["coverage"]["counts"]
        assert coverage["normalized_widgets"] == 155
        assert coverage["unclassified_widgets"] == 0
        field = next(item for item in contract["semantic_fields"] if item["printed_identifier"] == "100")
        assert field["value_type"] == "boolean"
        assert field["binding_status"] == "candidate"
        assert field["source_template_path"].endswith("RadioButtonGroup")

        groups = [item for item in contract["artifacts"][0]["fields"] if item["control_type"] == "exclusiveGroup"]
        assert len(groups) == 1
        group = groups[0]
        assert group["printed_identifier"] == "100"
        assert group["dataset_match_status"] == "unique_name_candidate"
        assert [state["label"] for state in group["control_states"]] == (
            ["Yes", "No"] if language == "en" else ["Oui", "Non"]
        )
        assert [state["value"] for state in group["control_states"]] == ["1", "2"]
        connected_fields = [
            item for item in contract["semantic_fields"]
            if item["method_version"] == "t2-schedule3-connected-corporation-flags-v1"
        ]
        assert len(connected_fields) == 5
        assert [item["occurrence"] for item in connected_fields] == list(range(5))
        assert all(
            item["printed_identifier"] == "205"
            and item["value_type"] == "decimal"
            and item["binding_status"] == "candidate_acroform_only"
            and item["dataset_match_status"] == "explicit_no_bind"
            and item["pdf_match_status"] == "unique_exact_path"
            and len(item["widgets"]) == 1
            and f"{('Row' if language == 'en' else 'Rangée')} {item['occurrence'] + 1}" in item["description"]
            for item in connected_fields
        )
        dividend_fields = [
            item for item in contract["semantic_fields"]
            if item["method_version"] == "t2-schedule3-part1-dividend-amounts-v1"
        ]
        expected_dividend_ids = {"240", "242"} if language == "en" else {"230", "235", "240", "242"}
        assert len(dividend_fields) == len(expected_dividend_ids) * 5
        assert {
            identifier: sorted(item["occurrence"] for item in dividend_fields
                               if item["printed_identifier"] == identifier)
            for identifier in expected_dividend_ids
        } == {identifier: list(range(5)) for identifier in expected_dividend_ids}
        assert all(
            item["value_type"] == "decimal"
            and item["binding_status"] == "candidate_acroform_only"
            and item["dataset_match_status"] == "explicit_no_bind"
            and item["pdf_match_status"] == "unique_exact_path"
            and len(item["widgets"]) == 1
            for item in dividend_fields
        )
        line230_fields = [
            item for item in contract["semantic_fields"]
            if item["identifier_kind"] == "line" and item["printed_identifier"] == "230"
        ]
        assert len(line230_fields) == 5
        assert [item["occurrence"] for item in line230_fields] == list(range(5))
        if language == "en":
            assert all(
                item["method_version"] == "t2-schedule3-line230-label-aligned-alias-v1"
                and item["dataset_match_status"] == "acroform_only_exact_path"
                and item["pdf_match_status"] == "unique_printed_identifier_aligned_widget"
                and item["binding_status"] == "candidate_acroform_only"
                and len(item["widgets"]) == 1
                for item in line230_fields
            )
            with sqlite3.connect(database) as db:
                anchor = db.execute(
                    "SELECT x0, x1 FROM page_text_spans WHERE sha256=? AND page_index=0 AND TRIM(text)='230'",
                    (manifest["sha256"],),
                ).fetchall()
            assert len(anchor) == 1
            anchor_x = sum(anchor[0]) / 2
            assert all(
                item["widgets"][0]["canonical_x0"] <= anchor_x <= item["widgets"][0]["canonical_x1"]
                for item in line230_fields
            )
        else:
            assert all(item["method_version"] == "t2-schedule3-part1-dividend-amounts-v1"
                       for item in line230_fields)
        line235_fields = [
            item for item in contract["semantic_fields"]
            if item["identifier_kind"] == "line" and item["printed_identifier"] == "235"
        ]
        assert len(line235_fields) == 5
        assert [item["occurrence"] for item in line235_fields] == list(range(5))
        if language == "en":
            assert all(
                item["method_version"] == "t2-schedule3-line235-static-label-aligned-alias-v1"
                and item["dataset_match_status"] == "acroform_only_exact_path"
                and item["pdf_match_status"] == "unique_printed_identifier_aligned_widget"
                and item["binding_status"] == "candidate_shared_xfa_alias_unwritable"
                and "Taxable dividends deductible from income" in item["description"]
                and "paragraph 113(1)(c)" in item["description"]
                and len(item["widgets"]) == 1
                for item in line235_fields
            )
            with sqlite3.connect(database) as db:
                anchor = db.execute(
                    "SELECT x0, x1 FROM page_text_spans WHERE sha256=? AND page_index=0 AND TRIM(text)='235'",
                    (manifest["sha256"],),
                ).fetchall()
            assert len(anchor) == 1
            anchor_x = sum(anchor[0]) / 2
            assert all(
                item["widgets"][0]["canonical_x0"] <= anchor_x <= item["widgets"][0]["canonical_x1"]
                for item in line235_fields
            )
        else:
            assert all(item["method_version"] == "t2-schedule3-part1-dividend-amounts-v1"
                       for item in line235_fields)
        part1_tax_fields = [
            item for item in contract["semantic_fields"]
            if item["method_version"] == "t2-schedule3-part1-tax-amounts-v1"
        ]
        assert len(part1_tax_fields) == 25
        assert {
            identifier: sorted(item["occurrence"] for item in part1_tax_fields
                               if item["printed_identifier"] == identifier)
            for identifier in {"250", "260", "265", "275", "280"}
        } == {identifier: list(range(5)) for identifier in {"250", "260", "265", "275", "280"}}
        assert all(
            item["value_type"] == "decimal"
            and item["binding_status"] == "candidate_acroform_only"
            and item["dataset_match_status"] == "explicit_no_bind"
            and item["pdf_match_status"] == "unique_exact_path"
            and len(item["widgets"]) == 1
            for item in part1_tax_fields
        )
        header_fields = {
            item["printed_identifier"]: item for item in contract["semantic_fields"]
            if item["method_version"] == "t2-schedule3-header-exact-path-v1"
        }
        assert set(header_fields) == {"business_number", "corporation_name", "tax_year_end"}
        assert {key: item["value_type"] for key, item in header_fields.items()} == {
            "business_number": "identifier", "corporation_name": "text", "tax_year_end": "date",
        }
        assert all(
            item["binding_status"] == "candidate"
            and item["dataset_match_status"] == "unique_name_candidate"
            and item["pdf_match_status"] == "unique_exact_path"
            and len(item["widgets"]) == 1
            for item in header_fields.values()
        )
        repeated_amount_fields = [
            item for item in contract["semantic_fields"]
            if item["method_version"] == "t2-schedule3-repeated-amount-codes-v1"
        ]
        assert len(repeated_amount_fields) == 6
        assert {
            code: sorted(item["occurrence"] for item in repeated_amount_fields
                         if item["printed_identifier"] == code)
            for code in {"1H", "1K", "2B"}
        } == {code: [0, 1] for code in {"1H", "1K", "2B"}}
        assert all(
            item["value_type"] == "decimal"
            and item["binding_status"] == "candidate"
            and item["dataset_match_status"] == "unique_name_candidate"
            and item["pdf_match_status"] == "unique_exact_path"
            and len(item["widgets"]) == 1
            for item in repeated_amount_fields
        )
        final_total_fields = [
            item for item in contract["semantic_fields"]
            if item["method_version"] == "t2-schedule3-final-totals-v1"
        ]
        assert len(final_total_fields) == 5
        assert {(item["identifier_kind"], item["printed_identifier"], item["occurrence"])
                for item in final_total_fields} == {
            ("line", "2E", 0), ("field_key", "part3_column_Q", 0),
            ("field_key", "part3_column_R", 0), ("amount_code", "4A", 0),
            ("amount_code", "4A", 1),
        }
        assert all(
            item["value_type"] == "decimal"
            and item["binding_status"] == "candidate"
            and item["dataset_match_status"] == "unique_name_candidate"
            and item["pdf_match_status"] == "unique_exact_path"
            and len(item["widgets"]) == 1
            for item in final_total_fields
        )
        part3_final_fields = [
            item for item in contract["semantic_fields"]
            if item["method_version"] == "t2-schedule3-part3-final-amounts-v1"
        ]
        assert len(part3_final_fields) == 14
        assert {
            code: sorted(item["occurrence"] for item in part3_final_fields
                         if item["printed_identifier"] == code)
            for code in {"430", "440"}
        } == {"430": list(range(7)), "440": list(range(7))}
        assert all(
            item["value_type"] == "decimal"
            and item["pdf_match_status"] == "unique_exact_path"
            and len(item["widgets"]) == 1
            for item in part3_final_fields
        )
        raw_children = [
            item for item in contract["artifacts"][0]["fields"]
            if item["control_type"] == "checkButton" and item["printed_identifier"] == "100"
        ]
        assert len(raw_children) == 2
        assert all(len(item["control_states"]) == 1 for item in raw_children)

        blank = read_form(pdf, database, "T2SCH3", manifest["edition"], language, [field["field_id"]])
        assert blank["fields"][0]["value"] is None
        assert blank["fields"][0]["value_status"] == "blank"
        for value in (True, False):
            output = tmp_path / f"t2sch3-{language}-line100-{value}.pdf"
            filled = fill_form(
                pdf, {field["field_id"]: value}, output, database,
                "T2SCH3", manifest["edition"], language,
            )
            assert filled["status"] == "written_with_readback"
            assert filled["readback"][field["field_id"]] is value
            readback = read_form(
                output, database, "T2SCH3", manifest["edition"], language, [field["field_id"]],
            )
            assert readback["fields"][0]["value"] is value
            assert readback["fields"][0]["value_status"] == "present"
            assert len(readback["fields"][0]["evidence"]) == 2

        with sqlite3.connect(database) as db:
            dependency = db.execute(
                "SELECT target_form_id, target_form_id_candidate, resolution_status "
                "FROM document_dependencies WHERE source_sha256=? AND target_form_id_candidate='T2SCH3'",
                (return_result["sha256"],),
            ).fetchall()
            assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert dependency
        assert set(dependency) == {("T2SCH3", "T2SCH3", "catalogued")}

        return_id = f"T2:{return_manifest['edition']}:line:011:0:text"
        return_output = tmp_path / f"t2-{language}-package.pdf"
        schedule_output = tmp_path / f"t2sch3-{language}-package.pdf"
        schedule_values = {field["field_id"]: True}
        schedule_values.update({item["field_id"]: "1" for item in connected_fields})
        schedule_values.update({
            item["field_id"]: f"{int(item['printed_identifier'])}.{item['occurrence'] + 1:02d}"
            for item in dividend_fields
        })
        schedule_values.update({
            item["field_id"]: f"230.{item['occurrence'] + 1:02d}"
            for item in line230_fields
        })
        schedule_values.update({
            item["field_id"]: f"235.{item['occurrence'] + 1:02d}"
            for item in line235_fields
            if language == "fr"
        })
        schedule_values.update({
            item["field_id"]: f"{int(item['printed_identifier'])}.{item['occurrence'] + 1:02d}"
            for item in part1_tax_fields
        })
        schedule_values.update({
            header_fields["business_number"]["field_id"]: "123456789RC0001",
            header_fields["corporation_name"]["field_id"]: "Example Corporation",
            header_fields["tax_year_end"]["field_id"]: "2025-12-31",
        })
        schedule_values.update({
            item["field_id"]: f"{index + 1}.50"
            for index, item in enumerate(repeated_amount_fields)
        })
        schedule_values.update({
            item["field_id"]: f"{index + 20}.75"
            for index, item in enumerate(final_total_fields)
        })
        schedule_values.update({
            item["field_id"]: f"{index + 30}.25"
            for index, item in enumerate(part3_final_fields)
        })
        package = fill_package(database, {
            "form_id": "T2", "edition_id": return_manifest["edition"], "language": language,
            "template": str(return_pdf), "output": str(return_output),
            "context": {"fiscal_period_end": "2025-12-31"},
            "values": {return_id: "Schedule 3 package test"},
            "schedule_outputs": [{
                "form_id": "T2SCH3", "edition_id": manifest["edition"],
                "artifact_sha256": manifest["sha256"], "language": language,
                "template": str(pdf), "output": str(schedule_output),
                "values": schedule_values,
            }],
        })
        assert return_output.is_file() and schedule_output.is_file()
        assert [(doc["form_id"], doc["role"]) for doc in package["generated_documents"]] == [
            ("T2", "return"), ("T2SCH3", "schedule"),
        ]
        assert package["generated_documents"][1]["readback"] == schedule_values
        if language == "en":
            with pytest.raises(ValueError, match="XFA value is shared"):
                fill_form(
                    pdf, {line235_fields[0]["field_id"]: "235.01"},
                    tmp_path / "line235-rejected.pdf", database,
                    "T2SCH3", manifest["edition"], language,
                )


@pytest.mark.parametrize(("language", "suffix", "writable_count"), [
    ("en", "25e", 149), ("fr", "25f", 154),
])
def test_t2sch3_complete_scoped_contract_through_cli(
    tmp_path, language, suffix, writable_count,
):
    from collections import Counter
    from jsonschema import Draft202012Validator

    pdf = SCHEDULES / f"t2sch3-fill-{suffix}.pdf"
    manifest_path = pdf.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch3-cli-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingested = cli("ingest", "--manifest", manifest_path, "--pdf", pdf,
                   "--database", database)
    assert ingested.returncode == 0, ingested.stderr
    assert json.loads(ingested.stdout)["read_ready"]
    assert json.loads(ingested.stdout)["fill_ready"]

    described = cli("describe", "--form", "T2SCH3", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    fields = contract["semantic_fields"]
    assert len(fields) == 154
    unwritable = [field for field in fields
                  if field["binding_status"] == "candidate_shared_xfa_alias_unwritable"]
    writable = [field for field in fields if field not in unwritable]
    assert len(writable) == writable_count
    assert len(unwritable) == (5 if language == "en" else 0)
    artifact = contract["artifacts"][0]
    assert artifact["read_status"] == artifact["fill_status"] == "supported"
    counts = artifact["coverage"]["counts"]
    assert counts["normalized_widgets"] == 155
    assert counts["unmapped_widgets"] == 9
    assert counts["unclassified_widgets"] == 0
    assert counts["unresolved_xfa_fields"] == 15

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", pdf, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    Draft202012Validator(schema).validate(blank_report)
    assert blank_report["status"] == "complete_for_selected_fields"
    assert len(blank_report["fields"]) == 154
    assert all(field["value_status"] == "blank" and field["evidence"]
               for field in blank_report["fields"])
    assert Counter(control["reason"] for control in blank_report["excluded_controls"]) == {
        "action_button_not_tax_data": 1,
        "warning_button_not_tax_data": 5,
        "page_metadata_not_tax_data": 8,
        "choice_option": 2,
        "internal_layout_metadata": 1,
    }
    blank_by_id = {field["field_id"]: field for field in blank_report["fields"]}

    values = {}
    for index, field in enumerate(writable):
        if field["value_type"] == "boolean":
            value = True
        elif field["value_type"] == "identifier":
            value = "123456789RC0001"
        elif field["value_type"] == "text":
            value = f"Field {index + 1}"
        elif field["value_type"] == "date":
            value = "2025-12-31"
        else:
            assert field["value_type"] == "decimal"
            value = f"{index + 1}.25"
        values[field["field_id"]] = value
    assert len(values) == writable_count

    values_path = tmp_path / f"t2sch3-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"t2sch3-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path,
                 "--output", output, "--form", "T2SCH3", "--edition", manifest["edition"],
                 "--language", language, "--database", database)
    assert filled.returncode == 0, filled.stderr
    fill_report = json.loads(filled.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert fill_report["readback"] == values

    read = cli("read", "--pdf", output, "--database", database)
    assert read.returncode == 0, read.stderr
    populated = json.loads(read.stdout)
    Draft202012Validator(schema).validate(populated)
    assert populated["status"] == "complete_for_selected_fields"
    assert populated["issues"] == []
    populated_by_id = {field["field_id"]: field for field in populated["fields"]}
    assert {field_id: item["value"] for field_id, item in populated_by_id.items()
            if field_id in values} == values
    assert all(
        populated_by_id[field["field_id"]]["raw_value"] == blank_by_id[field["field_id"]]["raw_value"]
        and populated_by_id[field["field_id"]]["value_status"] == blank_by_id[field["field_id"]]["value_status"]
        for field in unwritable
    )

    if unwritable:
        values_path.write_text(json.dumps({unwritable[0]["field_id"]: "235.01"}), encoding="utf-8")
        blocked = cli("fill", "--template", pdf, "--values", values_path,
                      "--output", tmp_path / "line235-unexpected-write.pdf",
                      "--form", "T2SCH3", "--edition", manifest["edition"],
                      "--language", language, "--database", database)
        assert blocked.returncode != 0
        assert "XFA value is shared" in blocked.stderr


@pytest.mark.parametrize("invalid_scope", ["field_count", "excluded_path"])
def test_t2sch3_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    pdf = SCHEDULES / "t2sch3-fill-25e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    scope = dict(manifest["capability_scope"])
    if invalid_scope == "field_count":
        scope["semantic_field_count"] -= 1
        error = "semantic_field_count mismatch"
    else:
        scope["excluded_xfa_paths"] = scope["excluded_xfa_paths"][:-1]
        error = "unclassified or out-of-scope controls"
    manifest["capability_scope"] = scope
    with pytest.raises(ValueError, match=error):
        ingest_pdf(pdf, manifest, tmp_path / f"bad-t2sch3-{invalid_scope}.sqlite")
