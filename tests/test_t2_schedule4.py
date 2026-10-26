"""Bilingual Schedule 4 ingestion and package output slice."""

import hashlib
import json
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.package_runtime import fill_package
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]
SOURCES = ROOT / "data/sources/t2-schedules"


def _ingest(database, path):
    pdf = ROOT / path
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    result = ingest_pdf(pdf, manifest, database)
    return pdf, manifest, result


def test_t2_schedule4_localized_mapping_does_not_replace_semantic_method_version(tmp_path):
    database = tmp_path / "t2sch4-bilingual.sqlite"
    _, en_manifest, _ = _ingest(database, "data/sources/t2-schedules/t2sch4-fill-25e.pdf")
    _, fr_manifest, _ = _ingest(database, "data/sources/t2-schedules/t2sch4-fill-25f.pdf")
    field_id = f"T2SCH4:{en_manifest['edition']}:amount_code:1H:0:decimal"

    en_contract = describe_form(database, "T2SCH4", "en", en_manifest["edition"])
    fr_contract = describe_form(database, "T2SCH4", "fr", fr_manifest["edition"])
    en_field = next(item for item in en_contract["semantic_fields"] if item["field_id"] == field_id)
    fr_field = next(item for item in fr_contract["semantic_fields"] if item["field_id"] == field_id)
    assert en_field["method_version"] == "t2-schedule4-repeated-part1-1h-v1"
    assert fr_field["method_version"] == "t2-schedule4-repeated-part1-1h-v1"
    assert "Subtotal" in en_field["description"]
    assert "Cas 1" in fr_field["description"]
    assert fr_field["dataset_match_status"] == "acroform_only_exact_path"


def test_t2_schedule4_loss_line_roundtrips_bilingually_and_generates_in_package(tmp_path):
    expected_counts = {
        "en": (495, 394, 403),
        "fr": (502, 394, 402),
    }
    expected_semantic_counts = {"en": 370, "fr": 370}
    expected_labels = {
        "en": "Line 130. Non-capital losses of previous tax years applied in the current tax year.",
        "fr": "Ligne 130. Montant des pertes autres qu'en capital des années précédentes utilisé durant l'année courante.",
    }

    for language, suffix in (("en", "e"), ("fr", "f")):
        database = tmp_path / f"t2sch4-{language}.sqlite"
        t2, t2_manifest, _ = _ingest(database, f"data/sources/t2/t2-fill-26{suffix}.pdf")
        pdf, manifest, result = _ingest(database, f"data/sources/t2-schedules/t2sch4-fill-25{suffix}.pdf")
        assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]
        assert (result["field_count"], result["widget_count"], result["xfa_field_count"]) == expected_counts[language]
        assert result["read_ready"] is True and result["fill_ready"] is True

        contract = describe_form(database, "T2SCH4", language, manifest["edition"])
        assert contract["localization"]["title"] == manifest["title"]
        assert contract["localization"]["purpose"] == manifest["purpose"]
        assert contract["artifacts"][0]["read_status"] == "supported"
        assert contract["artifacts"][0]["fill_status"] == "supported"
        assert len(contract["semantic_fields"]) == expected_semantic_counts[language]
        coverage = contract["artifacts"][0]["coverage"]["counts"]
        assert coverage["normalized_widgets"] == 370
        assert coverage["unclassified_widgets"] == 0
        account_markers = [
            item for item in contract["semantic_fields"]
            if item["method_version"] == "t2-schedule4-part7-account-marker-v1"
        ]
        assert len(account_markers) == 15
        assert [item["occurrence"] for item in account_markers] == list(range(15))
        assert all(
            item["identifier_kind"] == "field_key"
            and item["printed_identifier"] == "part7_account_number_program_marker"
            and item["value_type"] == "text"
            and item["access"] == "readOnly"
            and item["binding_status"] == "candidate_read_only_static"
            and item["pdf_match_status"] == "unique_exact_path"
            and len(item["widgets"]) == 1 and item["widgets"][0]["page_index"] == 5
            for item in account_markers
        )
        for table_index in range(3):
            table_markers = account_markers[table_index * 5:(table_index + 1) * 5]
            y_positions = [item["widgets"][0]["canonical_y0"] for item in table_markers]
            assert y_positions == sorted(y_positions)
            marker_words = "Table" if language == "en" else "tableau"
            assert all(marker_words in item["description"] for item in table_markers)
        marker_values = read_form(
            pdf, database, "T2SCH4", manifest["edition"], language,
            [item["field_id"] for item in account_markers],
        )
        assert marker_values["status"] == "complete_for_selected_fields"
        assert all(item["value"] == "RZ" and item["value_status"] == "present"
                   for item in marker_values["fields"])
        with pytest.raises(ValueError, match="read-only"):
            fill_form(
                pdf, {account_markers[0]["field_id"]: "RC"},
                tmp_path / f"t2sch4-{language}-marker-write.pdf", database,
                "T2SCH4", manifest["edition"], language,
            )
        part7_total = next(
            item for item in contract["semantic_fields"]
            if item["method_version"] == "t2-schedule4-part7-current-year-total-v1"
        )
        assert part7_total["identifier_kind"] == "field_key"
        assert part7_total["printed_identifier"] == "part7_current_year_losses_total"
        assert part7_total["value_type"] == "decimal"
        assert part7_total["binding_status"] == "candidate_acroform_only"
        assert part7_total["dataset_match_status"] == "acroform_only_exact_path"
        assert part7_total["pdf_match_status"] == "unique_exact_path"
        assert len(part7_total["widgets"]) == 1 and part7_total["widgets"][0]["page_index"] == 5
        assert (
            "line 335" in part7_total["description"].casefold()
            if language == "en" else "ligne 335" in part7_total["description"].casefold()
        )
        with sqlite3.connect(database) as db:
            total_rules = db.execute(
                "SELECT r.rule_kind,r.logic_status,rl.language,rl.rule_text,rl.condition_text "
                "FROM rules r JOIN rule_localizations rl USING(rule_id) "
                "JOIN rule_field_targets ft USING(rule_id) "
                "WHERE ft.field_id=? AND ft.target_sha256=? AND ft.target_template_path=?",
                (part7_total["field_id"], manifest["sha256"], part7_total["source_template_path"]),
            ).fetchall()
        assert len(total_rules) == 1
        rule_kind, logic_status, rule_language, rule_text, condition_text = total_rules[0]
        assert rule_kind == "conditional_instruction" and logic_status == "written_only"
        assert rule_language == language and "650" in rule_text and "650" in condition_text
        header_fields = {
            item["printed_identifier"]: item for item in contract["semantic_fields"]
            if item["method_version"] == "t2-schedule4-header-exact-path-v1"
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
        header_values = {
            header_fields["business_number"]["field_id"]: "123456789RC0001",
            header_fields["corporation_name"]["field_id"]: "Example Corporation",
            header_fields["tax_year_end"]["field_id"]: "2025-12-31",
        }

        for printed_line in ("602", "632"):
            rows = [
                item for item in contract["semantic_fields"]
                if item["printed_identifier"] == printed_line
            ]
            assert len(rows) == 5
            assert [item["occurrence"] for item in rows] == list(range(5))
            assert all(item["value_type"] == "date" for item in rows)
            assert all(item["dataset_match_status"] == "unique_name_candidate" for item in rows)
            assert all(item["pdf_match_status"] == "unique_name_candidate" for item in rows)
            row_word = "Row" if language == "en" else "Rangée"
            assert all(
                f"{row_word} {index}" in item["description"]
                for index, item in enumerate(rows, 1)
            )

        line = next(item for item in contract["semantic_fields"] if item["printed_identifier"] == "130")
        assert line["value_type"] == "decimal"
        assert line["binding_status"] == "candidate_acroform_only"
        assert line["pdf_match_status"] == "unique_name_candidate"
        assert line["description"].startswith(expected_labels[language])
        assert "331" in line["description"]
        assert line["widgets"] and all(widget["page_index"] == 1 for widget in line["widgets"])

        election = next(item for item in contract["semantic_fields"] if item["printed_identifier"] == "190")
        assert election["value_type"] == "boolean"
        assert election["binding_status"] == "candidate_acroform_only"
        assert election["pdf_match_status"] == "verified_single_checkbox"
        assert len(election["widgets"]) == 1
        election_id = election["field_id"]
        blank_election = read_form(pdf, database, "T2SCH4", manifest["edition"], language, [election_id])
        assert blank_election["fields"][0]["value"] is False
        assert blank_election["fields"][0]["value_status"] == "present"

        loss_rows = [
            item for item in contract["semantic_fields"]
            if item["printed_identifier"].startswith("P6-R")
        ]
        assert len(loss_rows) == 92
        assert sum(item["value_type"] == "year" for item in loss_rows) == 20
        assert sum(item["value_type"] == "decimal" for item in loss_rows) == 72
        assert all(item["widgets"] for item in loss_rows)
        loss_values = {}
        for item in loss_rows:
            _, row_part, column_part = item["printed_identifier"].split("-")
            row_number = int(row_part[1:])
            column_number = int(column_part[1:])
            loss_values[item["field_id"]] = (
                str(2000 + row_number) if item["value_type"] == "year"
                else f"{row_number * 1000 + column_number}.25"
            )

        partnership_rows = [
            item for item in contract["semantic_fields"]
            if item["printed_identifier"].startswith("P7-T")
        ]
        assert len(partnership_rows) == 105
        assert sum(item["value_type"] == "text" for item in partnership_rows) == 30
        assert sum(item["value_type"] == "decimal" for item in partnership_rows) == 75
        assert all(item["widgets"] and len(item["widgets"]) == 1 for item in partnership_rows)
        partnership_values = {}
        for item in partnership_rows:
            printed = item["printed_identifier"]
            row_match = re.search(r"-R(\d+)-", printed)
            column_match = re.search(r"-C(\d+)-", printed)
            table_match = re.search(r"-T(\d+)-", printed)
            assert row_match and column_match and table_match
            row_number, column_number, table_number = (
                int(row_match.group(1)), int(column_match.group(1)), int(table_match.group(1))
            )
            if item["value_type"] == "text":
                segment = printed.rsplit("-S", 1)[1]
                value = "123456789" if segment == "1" else "0001"
            elif item["value_type"] == "date":
                value = "2025-12-31"
            else:
                value = f"{table_number * 1000 + row_number * 10 + column_number}.75"
            partnership_values[item["field_id"]] = value
        unbound_amount_fields = [
            item for item in contract["semantic_fields"]
            if item["method_version"] == "t2-schedule4-unbound-amount-exact-path-v1"
        ]
        assert len(unbound_amount_fields) == (44 if language == "en" else 46)
        assert all(
            item["value_type"] == "decimal"
            and item["dataset_match_status"] == "acroform_only_exact_path"
            and item["binding_status"] == "candidate_acroform_only"
            and item["pdf_match_status"] == "unique_exact_path"
            and len(item["widgets"]) == 1
            for item in unbound_amount_fields
        )
        unbound_amount_values = {
            item["field_id"]: f"{index + 10}.75"
            for index, item in enumerate(unbound_amount_fields)
        }
        unbound_amount_values[part7_total["field_id"]] = "6543.21"
        if language == "fr":
            for printed_identifier in ("4B", "4I"):
                repeated = sorted(
                    (item for item in unbound_amount_fields
                     if item["identifier_kind"] == "amount_code"
                     and item["printed_identifier"] == printed_identifier),
                    key=lambda item: item["occurrence"],
                )
                assert [item["occurrence"] for item in repeated] == [0, 1]
                assert all(f"Cas {index}" in item["description"]
                           for index, item in enumerate(repeated, 1))
                assert [item["widgets"][0]["widget_index"] for item in repeated] == sorted(
                    item["widgets"][0]["widget_index"] for item in repeated
                )
                with sqlite3.connect(database) as db:
                    targeted = db.execute(
                        "SELECT ft.field_id, count(DISTINCT ft.rule_id) "
                        "FROM rule_field_targets ft WHERE ft.target_sha256=? "
                        "AND ft.target_template_path IN (?,?) GROUP BY ft.field_id",
                        (manifest["sha256"], *(item["source_template_path"] for item in repeated)),
                    ).fetchall()
                assert {field_id: count for field_id, count in targeted} == {
                    repeated[0]["field_id"]: 1,
                }
        else:
            repeated_3f = sorted(
                (item for item in unbound_amount_fields
                 if item["identifier_kind"] == "amount_code" and item["printed_identifier"] == "3F"),
                key=lambda item: item["occurrence"],
            )
            assert [item["occurrence"] for item in repeated_3f] == [0, 1]
            assert "Subtotal" in repeated_3f[0]["description"]
            assert "Amount 3F" in repeated_3f[1]["description"]
            assert [item["widgets"][0]["widget_index"] for item in repeated_3f] == sorted(
                item["widgets"][0]["widget_index"] for item in repeated_3f
            )
            with sqlite3.connect(database) as db:
                targets = db.execute(
                    "SELECT ft.field_id,count(DISTINCT ft.rule_id) "
                    "FROM rule_field_targets ft WHERE ft.target_sha256=? "
                    "AND ft.target_template_path=? GROUP BY ft.field_id",
                    (manifest["sha256"], repeated_3f[0]["source_template_path"]),
                ).fetchall()
            assert {field_id: count for field_id, count in targets} == {
                repeated_3f[0]["field_id"]: 1,
            }
        label_aligned_fields = [
            item for item in contract["semantic_fields"]
            if item["method_version"] == "t2-schedule4-label-aligned-alias-v1"
        ]
        assert len(label_aligned_fields) == (3 if language == "en" else 0)
        for item in label_aligned_fields:
            assert item["identifier_kind"] == "amount_code"
            assert item["printed_identifier"] in {"1F", "1G", "1I"}
            assert item["dataset_match_status"] == "acroform_only_exact_path"
            assert item["pdf_match_status"] == "unique_printed_label_aligned_widget"
            assert item["binding_status"] == "candidate_acroform_only"
            assert len(item["widgets"]) == 1
            with sqlite3.connect(database) as db:
                anchor = db.execute(
                    "SELECT y0, y1 FROM page_text_spans WHERE sha256=? AND page_index=0 AND TRIM(text)=?",
                    (manifest["sha256"], item["printed_identifier"]),
                ).fetchall()
            assert len(anchor) == 1
            anchor_center = sum(anchor[0]) / 2
            widget = item["widgets"][0]
            assert abs((widget["canonical_y0"] + widget["canonical_y1"]) / 2 - anchor_center) <= 2
        line_1i = next(item for item in label_aligned_fields if item["printed_identifier"] == "1I") if language == "en" else None
        if line_1i:
            assert line_1i["description"] == 'Amount 1I. Subtotal (amount 1A minus amount 1H; if positive, enter "0").'
            assert line_1i["filling_instructions"] == line_1i["description"]
            assert line_1i["description_extraction_method"] == "page_text_span_widget_alignment"
        unbound_amount_values.update({
            item["field_id"]: f"{900 + index}.25"
            for index, item in enumerate(label_aligned_fields)
        })
        amount_8a = sorted(
            (item for item in unbound_amount_fields
             if item["identifier_kind"] == "amount_code" and item["printed_identifier"] == "8A"),
            key=lambda item: item["occurrence"],
        )
        assert [item["occurrence"] for item in amount_8a] == [0, 1]
        assert all("8A" in item["description"] for item in amount_8a)
        assert all(len(item["widgets"]) == 1 for item in amount_8a)
        if language == "en":
            english_line_1h = sorted(
                (item for item in contract["semantic_fields"]
                 if item["identifier_kind"] == "amount_code" and item["printed_identifier"] == "1H"),
                key=lambda item: item["occurrence"],
            )
            assert [item["occurrence"] for item in english_line_1h] == [0, 1]
            assert all(item["method_version"] == "t2-schedule4-repeated-part1-1h-v1"
                       and item["dataset_match_status"] == "acroform_only_exact_path"
                       and item["binding_status"] == "candidate_acroform_only"
                       and len(item["widgets"]) == 1 for item in english_line_1h)
            assert "Subtotal" in english_line_1h[0]["description"]
            assert "Instance 2" in english_line_1h[1]["description"]
            with sqlite3.connect(database) as db:
                h_rules = db.execute(
                    "SELECT s.field_id,count(DISTINCT ft.rule_id) "
                    "FROM field_bindings b JOIN semantic_fields s USING(field_id) "
                    "LEFT JOIN rule_field_targets ft ON ft.field_id=s.field_id "
                    "AND ft.target_sha256=b.sha256 AND ft.target_template_path=b.template_path "
                    "WHERE b.sha256=? AND s.printed_identifier='1H' GROUP BY s.field_id ORDER BY s.occurrence",
                    (manifest["sha256"],),
                ).fetchall()
            assert h_rules == [(english_line_1h[0]["field_id"], 1),
                               (english_line_1h[1]["field_id"], 0)]
            unbound_amount_values.update({
                english_line_1h[0]["field_id"]: "9999.75",
                english_line_1h[1]["field_id"]: "10000.25",
            })
        for line_number in ("102", "302", "402", "502"):
            occurrences = sorted(
                item["occurrence"] for item in unbound_amount_fields
                if item["identifier_kind"] == "line" and item["printed_identifier"] == line_number
            )
            assert occurrences == [0, 1]
        date_values = {
            item["field_id"]: "2025-12-31"
            for item in contract["semantic_fields"]
            if item["printed_identifier"] in {"602", "632"}
        }
        assert len(date_values) == 10

        field_id = line["field_id"]
        blank = read_form(pdf, database, "T2SCH4", manifest["edition"], language, [field_id])
        assert blank["fields"][0]["value"] is None
        assert blank["fields"][0]["value_status"] == "blank"
        assert blank["fields"][0]["evidence"]

        schedule_output = tmp_path / f"t2sch4-{language}-filled.pdf"
        t2_output = tmp_path / f"t2-{language}-filled.pdf"
        return_id = f"T2:{t2_manifest['edition']}:line:011:0:text"
        report = fill_package(database, {
            "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
            "template": str(t2), "output": str(t2_output),
            "context": {"fiscal_period_end": "2025-12-31"},
            "values": {return_id: "Schedule 4 package test"},
            "schedule_outputs": [{
                "form_id": "T2SCH4", "edition_id": manifest["edition"],
                "artifact_sha256": manifest["sha256"], "language": language,
                "template": str(pdf), "output": str(schedule_output),
                "values": {
                    field_id: "1234.56", election_id: language == "en",
                    **loss_values, **partnership_values, **date_values, **unbound_amount_values, **header_values,
                },
            }],
        })
        assert t2_output.is_file() and schedule_output.is_file()
        assert [(item["form_id"], item["role"]) for item in report["generated_documents"]] == [
            ("T2", "return"), ("T2SCH4", "schedule")
        ]
        expected_election = language == "en"
        assert report["generated_documents"][1]["readback"] == {
            field_id: "1234.56", election_id: expected_election,
            **loss_values, **partnership_values, **date_values, **unbound_amount_values, **header_values,
        }
        assert report["generated_documents"][1]["status"] == "written_with_readback"
        assert read_form(
            schedule_output, database, "T2SCH4", manifest["edition"], language, [field_id]
        )["fields"][0]["value"] == "1234.56"
        assert read_form(
            schedule_output, database, "T2SCH4", manifest["edition"], language, [election_id]
        )["fields"][0]["value"] is expected_election
        table_readback = read_form(
            schedule_output, database, "T2SCH4", manifest["edition"], language, list(loss_values)
        )
        assert {item["field_id"]: item["value"] for item in table_readback["fields"]} == loss_values
        partnership_readback = read_form(
            schedule_output, database, "T2SCH4", manifest["edition"], language,
            list(partnership_values) + list(date_values),
        )
        assert {item["field_id"]: item["value"] for item in partnership_readback["fields"]} == {
            **partnership_values, **date_values,
        }
        part1_to_5_readback = read_form(
            schedule_output, database, "T2SCH4", manifest["edition"], language,
            list(unbound_amount_values),
        )
        assert {item["field_id"]: item["value"] for item in part1_to_5_readback["fields"]} == unbound_amount_values

        with pytest.raises(ValueError, match="requires a decimal string"):
            fill_form(
                pdf, {field_id: "not-a-number"}, tmp_path / f"t2sch4-{language}-invalid.pdf", database,
                "T2SCH4", manifest["edition"], language,
            )
        assert not (tmp_path / f"t2sch4-{language}-invalid.pdf").exists()


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2_schedule4_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    pdf = SOURCES / f"t2sch4-fill-25{suffix}.pdf"
    manifest_path = pdf.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch4-cli-{language}.sqlite"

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
    described = cli("describe", "--form", "T2SCH4", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    fields = contract["semantic_fields"]
    assert len(fields) == 370
    assert all(field["description"] and len(field["widgets"]) == 1 for field in fields)
    readonly = [field for field in fields if field["access"] == "readOnly"
                or field["binding_status"] == "candidate_read_only_static"]
    writable = [field for field in fields if field not in readonly]
    assert len(readonly) == 16 and len(writable) == 354
    counts = contract["artifacts"][0]["coverage"]["counts"]
    assert counts["normalized_widgets"] == 370
    assert counts["unmapped_widgets"] == 24
    assert counts["unclassified_widgets"] == counts["unclassified_pdf_fields"] == 0
    excluded_xfa_count = 33 if language == "en" else 32
    assert counts["unresolved_xfa_fields"] == excluded_xfa_count

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", pdf, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    Draft202012Validator(schema).validate(blank_report)
    assert blank_report["status"] == "complete_for_selected_fields"
    assert len(blank_report["fields"]) == 370
    assert len(blank_report["excluded_controls"]) == excluded_xfa_count
    assert all(field["evidence"] for field in blank_report["fields"])
    blank_by_id = {field["field_id"]: field for field in blank_report["fields"]}

    values = {}
    for index, field in enumerate(writable):
        if field["value_type"] == "decimal":
            value = f"{index + 1}.25"
        elif field["value_type"] == "boolean":
            value = index % 2 == 0
        elif field["value_type"] == "date":
            value = "2025-12-31"
        elif field["value_type"] == "year":
            value = "2025"
        elif field["value_type"] == "identifier":
            value = "123456789RC0001" if field["printed_identifier"] == "business_number" else "123456789"
        else:
            assert field["value_type"] == "text"
            value = f"Input {index + 1}"
        values[field["field_id"]] = value
    values_path = tmp_path / f"t2sch4-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"t2sch4-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path,
                 "--output", output, "--form", "T2SCH4", "--edition", manifest["edition"],
                 "--language", language, "--database", database)
    assert filled.returncode == 0, filled.stderr
    fill_report = json.loads(filled.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert fill_report["readback"] == values
    assert len(fill_report["written"]) == 354

    read = cli("read", "--pdf", output, "--database", database)
    assert read.returncode == 0, read.stderr
    populated = json.loads(read.stdout)
    Draft202012Validator(schema).validate(populated)
    assert populated["status"] == "complete_for_selected_fields"
    assert populated["issues"] == []
    populated_by_id = {field["field_id"]: field for field in populated["fields"]}
    assert {field_id: item["value"] for field_id, item in populated_by_id.items()
            if field_id in values} == values
    assert all(populated_by_id[field["field_id"]]["value"] == blank_by_id[field["field_id"]]["value"]
               and populated_by_id[field["field_id"]]["raw_value"] == blank_by_id[field["field_id"]]["raw_value"]
               for field in readonly)


@pytest.mark.parametrize("invalid_scope", ["field_count", "excluded_path"])
def test_t2_schedule4_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    pdf = SOURCES / "t2sch4-fill-25e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"] = dict(manifest["capability_scope"])
    if invalid_scope == "field_count":
        manifest["capability_scope"]["semantic_field_count"] -= 1
        expected_error = "semantic_field_count mismatch"
    else:
        manifest["capability_scope"]["excluded_xfa_paths"] = ["form1.Page1.unknown"]
        expected_error = "unclassified or out-of-scope controls"
    with pytest.raises(ValueError, match=expected_error):
        ingest_pdf(pdf, manifest, tmp_path / "t2sch4-drift.sqlite")
