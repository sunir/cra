"""Schedule 18's full current semantic slice runs through bilingual package fill."""

import hashlib
import json
import subprocess
import sqlite3
import sys
from pathlib import Path

import pytest

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.package_runtime import fill_package
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]


def test_t2_schedule18_full_mapped_slice_roundtrips_in_bilingual_package(tmp_path):
    expected_counts = {"en": (258, 173, 178), "fr": (257, 173, 178)}
    expected_label = {
        "en": "Line 101. Refundable capital gains tax on hand at the end of the previous year.",
        "fr": "Ligne 101. Impôt en main remboursable au titre des gains en capital à la fin de l'année précédente.",
    }

    for language, suffix in (("en", "e"), ("fr", "f")):
        database = tmp_path / f"t2sch18-{language}.sqlite"
        t2 = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
        t2_manifest = json.loads(t2.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        return_result = ingest_pdf(t2, t2_manifest, database)

        schedule = ROOT / f"data/sources/t2-schedules/t2sch18-fill-19{suffix}.pdf"
        manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        result = ingest_pdf(schedule, manifest, database)
        assert hashlib.sha256(schedule.read_bytes()).hexdigest() == manifest["sha256"]
        assert (result["field_count"], result["widget_count"], result["xfa_field_count"]) == expected_counts[language]
        assert result["read_ready"] is True and result["fill_ready"] is True

        contract = describe_form(database, "T2SCH18", language, manifest["edition"])
        assert contract["localization"]["title"] == manifest["title"]
        assert contract["localization"]["purpose"] == manifest["purpose"]
        assert contract["artifacts"][0]["read_status"] == "supported"
        assert contract["artifacts"][0]["fill_status"] == "supported"
        coverage = contract["artifacts"][0]["coverage"]
        expected_unclassified = 0
        assert coverage["counts"]["normalized_widgets"] == 154
        assert coverage["counts"]["unclassified_widgets"] == expected_unclassified
        assert coverage["counts"]["unclassified_xfa_fields"] == expected_unclassified
        assert coverage["counts"]["unclassified_pdf_fields"] == expected_unclassified
        if language == "en":
            assert coverage["counts"]["unmapped_widgets"] == 19
            assert coverage["counts"]["unmapped_pdf_fields"] == 19
            numbered_footnotes = [
                field for field in coverage["unmapped_pdf_fields"]
                if "Footnote6_Number" in field["field_name"]
            ]
            assert len(numbered_footnotes) == 3
            assert all(field["field_type"] == "/Btn"
                       and field["status"] == "warning_button_not_tax_data"
                       for field in numbered_footnotes)
        assert len(contract["semantic_fields"]) == 154

        fields = contract["semantic_fields"]
        assert len(fields) == 154
        assert sum(field["value_type"] == "decimal" for field in fields) == 151
        assert all(field["description"] for field in fields)
        assert all(field["binding_status"] == "candidate" and len(field["widgets"]) == 1 for field in fields)
        assert all(widget["x1"] > widget["x0"] and widget["y1"] > widget["y0"]
                   for field in fields for widget in field["widgets"])
        headers = {
            field["printed_identifier"]: field for field in fields if field["identifier_kind"] == "other"
        }
        assert set(headers) == {"business_number", "corporation_name", "fiscal_period_end"}
        assert headers["business_number"]["value_type"] == "identifier"
        assert headers["corporation_name"]["value_type"] == "text"
        assert headers["fiscal_period_end"]["value_type"] == "date"
        assert all(field["pdf_match_status"] == "unique_exact_path" for field in headers.values())
        fiscal_date_pdf_name = headers["fiscal_period_end"]["widgets"][0]["field_name"]
        if language == "en":
            assert fiscal_date_pdf_name.endswith("DateYYYYMMDD_Comb[0]")
        else:
            assert fiscal_date_pdf_name.endswith("DateYYYYMMDD_Comb_Top[0].DateYYYYMMDD_Comb[0]")
        if language == "en":
            assert headers["business_number"]["description"].startswith("Business number.")
            assert headers["corporation_name"]["description"] == "Corporation's name"
            assert headers["fiscal_period_end"]["description"].startswith("Tax year-end.")
        else:
            assert headers["business_number"]["description"].startswith("Numéro d'entreprise.")
            assert headers["corporation_name"]["description"] == "Nom de la société"
            assert headers["fiscal_period_end"]["description"].startswith("Fin de l'année d'imposition.")
        line = next(field for field in fields if field["printed_identifier"] == "101")
        assert line["value_type"] == "decimal"
        assert line["description"] == expected_label[language]
        assert line["binding_status"] == "candidate"
        assert len(line["widgets"]) == 1
        widget = line["widgets"][0]
        assert widget["page_index"] == 0
        assert widget["coordinate_space"] == "pdf_user_space_bottom_left_points"
        assert widget["x1"] > widget["x0"] and widget["y1"] > widget["y0"]
        part1 = {
            field["printed_identifier"]: field for field in fields
            if field["identifier_kind"] == "line" and field["printed_identifier"] in {"120", "1A"}
            and field["occurrence"] == 0
        }
        assert set(part1) == {"120", "1A"}
        assert part1["120"]["description"] == (
            "Line 120. Taxed capital gains for the year." if language == "en"
            else "Ligne 120. Gains en capital imposés pour l'année."
        )
        assert part1["1A"]["description"] == (
            "Taxable income for the year. Amount from line 360 of the T2 Corporation Income Tax Return."
            if language == "en" else
            "Revenu imposable pour l'année. Montant de la ligne 360 de la T2 Déclaration de revenus des sociétés."
        )
        assert all(field["value_type"] == "decimal" and field["binding_status"] == "candidate"
                   and field["pdf_match_status"] == "unique_exact_path" and len(field["widgets"]) == 1
                   for field in part1.values())
        line160 = sorted((field for field in fields
                          if field["identifier_kind"] == "line" and field["printed_identifier"] == "160"),
                         key=lambda field: field["occurrence"])
        assert len(line160) == 2
        assert [field["occurrence"] for field in line160] == [0, 1]
        assert line160[0]["source_template_path"] != line160[1]["source_template_path"]
        assert line160[0]["description"].startswith(
            "Line 160." if language == "en" else "Ligne 160."
        )
        assert ("Instance 2." if language == "en" else "Cas 2.") in line160[1]["description"]
        for code, occurrences in (("2B", [0, 1]), ("2C", [0, 1]), ("2D", [0, 1]),
                                  ("2E", [0, 1]), ("2F", [0, 1, 2, 3])):
            amount_fields = sorted((field for field in fields
                                    if field["identifier_kind"] == "amount_code"
                                    and field["printed_identifier"] == code),
                                   key=lambda field: field["occurrence"])
            assert [field["occurrence"] for field in amount_fields] == occurrences
            assert all(field["binding_status"] == "candidate"
                       and field["pdf_match_status"] == "unique_exact_path"
                       and len(field["widgets"]) == 1 for field in amount_fields)
        line170 = sorted((field for field in fields
                          if field["identifier_kind"] == "line" and field["printed_identifier"] == "170"),
                         key=lambda field: field["occurrence"])
        assert [field["occurrence"] for field in line170] == [0, 1]
        assert ("Part 2." if language == "en" else "section 2.") in line170[1]["description"]
        for code, occurrences in (("10C", [0, 1]), ("7A", [0, 1, 2, 3]), ("8A", [0, 1])):
            amount_fields = sorted((field for field in fields
                                    if field["identifier_kind"] == "amount_code"
                                    and field["printed_identifier"] == code),
                                   key=lambda field: field["occurrence"])
            assert [field["occurrence"] for field in amount_fields] == occurrences
            assert all(field["binding_status"] == "candidate" and len(field["widgets"]) == 1
                       for field in amount_fields)
            assert all(field["pdf_match_status"] == "unique_exact_path"
                       for field in amount_fields if field["occurrence"] > 0)
        line120 = sorted((field for field in fields
                          if field["identifier_kind"] == "line" and field["printed_identifier"] == "120"),
                         key=lambda field: field["occurrence"])
        assert [field["occurrence"] for field in line120] == [0, 1, 2]
        line360 = sorted((field for field in fields
                          if field["identifier_kind"] == "line" and field["printed_identifier"] == "360"),
                         key=lambda field: field["occurrence"])
        assert [field["occurrence"] for field in line360] == [0, 1]
        assert [field["occurrence"] for field in line170] == [0, 1]
        for code, occurrences in (("4A", [0, 1, 2, 3]), ("6C", [0, 1])):
            mapped = sorted((field for field in fields
                             if field["identifier_kind"] == "amount_code"
                             and field["printed_identifier"] == code), key=lambda field: field["occurrence"])
            assert [field["occurrence"] for field in mapped] == occurrences
            assert all(len(field["widgets"]) == 1 for field in mapped)
            assert all(field["pdf_match_status"] == "unique_exact_path"
                       for field in mapped if field["occurrence"] > 0)
        ontario_keys = {field["printed_identifier"] for field in fields
                        if field["identifier_kind"] == "field_key"}
        assert {
            "ontario_taxable_income_part4", "total_taxable_income_part4",
            "ontario_taxable_income_ratio_part4", "ontario_basic_rate_of_tax",
        } <= ontario_keys
        basic_rates = sorted((field for field in fields
                              if field["identifier_kind"] == "field_key"
                              and field["printed_identifier"] == "ontario_basic_rate_of_tax"),
                             key=lambda field: field["occurrence"])
        assert [field["occurrence"] for field in basic_rates] == [0, 1, 2]
        assert any(field["printed_identifier"] == "360" and field["occurrence"] == 0 for field in fields)
        manitoba_keys = {field["printed_identifier"] for field in fields if field["identifier_kind"] == "field_key"}
        assert {
            "manitoba_taxable_income_part8", "total_taxable_income_part8",
            "manitoba_taxable_income_ratio_part8",
        } <= manitoba_keys
        provincial_codes = {"BC", "NB", "NL", "NO", "NS", "NT", "NU", "PE", "SK", "XO", "YT"}
        part11_keys = {field["printed_identifier"] for field in fields
                       if field["identifier_kind"] == "field_key"}
        for code in provincial_codes:
            assert f"part11_{code.lower()}_taxable_income" in part11_keys
            assert f"part11_{code.lower()}_income_tax_rate_divided_by_28" in part11_keys
        total_income = sorted((field for field in fields
                               if field["identifier_kind"] == "field_key"
                               and field["printed_identifier"] == "part11_total_taxable_income"),
                              key=lambda field: field["occurrence"])
        assert [field["occurrence"] for field in total_income] == list(range(11))
        line190 = sorted((field for field in fields
                                 if field["identifier_kind"] == "line"
                                 and field["printed_identifier"] == "190"),
                                key=lambda field: field["occurrence"])
        line210_part11 = sorted((field for field in fields
                                 if field["identifier_kind"] == "line"
                                 and field["printed_identifier"] == "210"),
                                key=lambda field: field["occurrence"])
        assert [field["occurrence"] for field in line190] == list(range(12))
        line190_part11 = [field for field in line190 if field["occurrence"] > 0]
        assert [field["occurrence"] for field in line190_part11] == list(range(1, 12))
        assert ("line 788" if language == "en" else "ligne 788") in line190[0]["description"].lower()
        assert [field["occurrence"] for field in line210_part11] == list(range(11))
        assert all(field["pdf_match_status"] == "unique_exact_path" for field in
                   total_income + line190 + line210_part11)

        field_id = line["field_id"]
        all_field_ids = [field["field_id"] for field in fields]
        blank = read_form(schedule, database, "T2SCH18", manifest["edition"], language, all_field_ids)
        assert len(blank["fields"]) == 154
        assert all(item["value"] is None and item["value_status"] == "blank" for item in blank["fields"])
        assert all(item["evidence"] for item in blank["fields"])

        schedule_output = tmp_path / f"t2sch18-{language}-filled.pdf"
        t2_output = tmp_path / f"t2-{language}-with-sch18.pdf"
        return_field_id = f"T2:{t2_manifest['edition']}:line:011:0:text"
        schedule_values = {
            field["field_id"]: (
                "123456789RC0001" if field["value_type"] == "identifier"
                else "Example Capital Corporation" if field["value_type"] == "text"
                else "2025-12-31" if field["value_type"] == "date"
                else "1234.56" if field["field_id"] == field_id
                else f"{index + 10}.25"
            )
            for index, field in enumerate(fields)
        }
        report = fill_package(database, {
            "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
            "template": str(t2), "output": str(t2_output),
            "context": {"fiscal_period_end": "2025-12-31"},
            "values": {return_field_id: "Schedule 18 package test"},
            "schedule_outputs": [{
                "form_id": "T2SCH18", "edition_id": manifest["edition"],
                "artifact_sha256": manifest["sha256"], "language": language,
                "template": str(schedule), "output": str(schedule_output),
                "values": schedule_values,
            }],
        })
        assert t2_output.is_file() and schedule_output.is_file()
        assert [(doc["form_id"], doc["role"]) for doc in report["generated_documents"]] == [
            ("T2", "return"), ("T2SCH18", "schedule")
        ]
        assert report["generated_documents"][1]["readback"] == schedule_values
        assert report["generated_documents"][1]["status"] == "written_with_readback"
        schedule_readback = read_form(
            schedule_output, database, "T2SCH18", manifest["edition"], language, all_field_ids,
        )
        assert {item["field_id"]: item["value"] for item in schedule_readback["fields"]} == schedule_values

        zero_output = tmp_path / f"t2sch18-{language}-zero.pdf"
        assert fill_form(
            schedule, {field_id: "0"}, zero_output, database,
            "T2SCH18", manifest["edition"], language,
        )["readback"] == {field_id: "0"}

        with sqlite3.connect(database) as db:
            dependencies = db.execute(
                "SELECT target_form_id, target_form_id_candidate, logic_status, resolution_status "
                "FROM document_dependencies WHERE source_sha256=? AND target_form_id_candidate='T2SCH18'",
                (return_result["sha256"],),
            ).fetchall()
            line160_rules = db.execute(
                "SELECT DISTINCT t.field_id, r.rule_kind, r.logic_status, l.rule_text "
                "FROM rule_field_targets t JOIN rules r USING(rule_id) "
                "JOIN rule_localizations l USING(rule_id) "
                "WHERE t.target_sha256=? AND l.language=? AND t.field_id LIKE '%line:160:%'",
                (manifest["sha256"], language),
            ).fetchall()
            part2_rule_targets = db.execute(
                "SELECT DISTINCT t.field_id, r.rule_kind, r.logic_status, l.rule_text "
                "FROM rule_field_targets t JOIN rules r USING(rule_id) "
                "JOIN rule_localizations l USING(rule_id) "
                "WHERE t.target_sha256=? AND l.language=? AND t.field_id IN (?, ?)",
                (manifest["sha256"], language,
                 f"T2SCH18:{manifest['edition']}:amount_code:2B:0:decimal",
                 f"T2SCH18:{manifest['edition']}:line:170:0:decimal"),
            ).fetchall()
            manitoba_ratio_rule = db.execute(
                "SELECT r.rule_kind, r.logic_status, l.rule_text FROM rule_field_targets t "
                "JOIN rules r USING(rule_id) JOIN rule_localizations l USING(rule_id) "
                "WHERE t.target_sha256=? AND l.language=? AND t.field_id=?",
                (manifest["sha256"], language,
                 f"T2SCH18:{manifest['edition']}:field_key:manitoba_taxable_income_ratio_part8:0:decimal"),
            ).fetchall()
            part11_formula_rule = db.execute(
                "SELECT r.rule_kind, r.logic_status, l.rule_text FROM rule_field_targets t "
                "JOIN rules r USING(rule_id) JOIN rule_localizations l USING(rule_id) "
                "WHERE t.target_sha256=? AND l.language=? AND t.field_id=?",
                (manifest["sha256"], language,
                 f"T2SCH18:{manifest['edition']}:line:210:0:decimal"),
            ).fetchall()
            line190_rule = db.execute(
                "SELECT r.rule_kind, r.logic_status, l.rule_text FROM rule_field_targets t "
                "JOIN rules r USING(rule_id) JOIN rule_localizations l USING(rule_id) "
                "WHERE t.target_sha256=? AND l.language=? AND t.field_id=?",
                (manifest["sha256"], language,
                 f"T2SCH18:{manifest['edition']}:line:190:0:decimal"),
            ).fetchall()
            ontario_rules = db.execute(
                "SELECT t.field_id, r.rule_kind, r.logic_status FROM rule_field_targets t "
                "JOIN rules r USING(rule_id) JOIN rule_localizations l USING(rule_id) "
                "WHERE t.target_sha256=? AND l.language=? AND t.field_id IN (?, ?)",
                (manifest["sha256"], language,
                 f"T2SCH18:{manifest['edition']}:field_key:ontario_taxable_income_ratio_part4:0:decimal",
                 f"T2SCH18:{manifest['edition']}:amount_code:6C:0:decimal"),
            ).fetchall()
            assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert dependencies
        assert all(row == ("T2SCH18", "T2SCH18", "written_only", "catalogued") for row in dependencies)
        assert len(line160_rules) == 1
        assert line160_rules[0][0].endswith(":line:160:0:decimal")
        assert line160_rules[0][1:3] == ("calculation_instruction", "written_only")
        assert line160_rules[0][3] == line160[0]["description"]
        assert {row[0] for row in part2_rule_targets} == {
            f"T2SCH18:{manifest['edition']}:amount_code:2B:0:decimal",
            f"T2SCH18:{manifest['edition']}:line:170:0:decimal",
        }
        assert all(row[1:3] == ("calculation_instruction", "written_only")
                   for row in part2_rule_targets)
        assert manitoba_ratio_rule
        assert all(row[:2] == ("calculation_instruction", "written_only")
                   for row in manitoba_ratio_rule)
        assert part11_formula_rule
        assert all(row[:2] == ("calculation_instruction", "written_only")
                   for row in part11_formula_rule)
        assert line190_rule
        assert all(row[1] == "written_only" for row in line190_rule)
        assert {(row[0], row[1], row[2]) for row in ontario_rules} == {
            (f"T2SCH18:{manifest['edition']}:field_key:ontario_taxable_income_ratio_part4:0:decimal",
             "calculation_instruction", "written_only"),
            (f"T2SCH18:{manifest['edition']}:amount_code:6C:0:decimal",
             "calculation_instruction", "written_only"),
        }


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2_schedule18_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    from jsonschema import Draft202012Validator

    schedule = ROOT / f"data/sources/t2-schedules/t2sch18-fill-19{suffix}.pdf"
    manifest_path = schedule.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch18-cli-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingested = cli("ingest", "--manifest", manifest_path, "--pdf", schedule,
                   "--database", database)
    assert ingested.returncode == 0, ingested.stderr
    assert json.loads(ingested.stdout)["read_ready"]
    assert json.loads(ingested.stdout)["fill_ready"]

    described = cli("describe", "--form", "T2SCH18", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    fields = contract["semantic_fields"]
    assert len(fields) == 154
    assert all(field["binding_status"] == "candidate" for field in fields)
    artifact = contract["artifacts"][0]
    assert artifact["read_status"] == artifact["fill_status"] == "supported"
    counts = artifact["coverage"]["counts"]
    assert counts["normalized_widgets"] == 154
    assert counts["unmapped_widgets"] == 19
    assert counts["unclassified_widgets"] == 0
    assert counts["unresolved_xfa_fields"] == 24

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", schedule, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    Draft202012Validator(schema).validate(blank_report)
    assert blank_report["status"] == "complete_for_selected_fields"
    assert len(blank_report["fields"]) == 154
    assert len(blank_report["excluded_controls"]) == 24
    assert all(field["value_status"] == "blank" and field["evidence"]
               for field in blank_report["fields"])
    excluded_reasons = {}
    for control in blank_report["excluded_controls"]:
        excluded_reasons[control["reason"]] = excluded_reasons.get(control["reason"], 0) + 1
    assert excluded_reasons == {
        "action_button_not_tax_data": 1,
        "warning_button_not_tax_data": 15,
        "page_metadata_not_tax_data": 8,
    }

    values = {}
    for index, field in enumerate(fields):
        if field["value_type"] == "identifier":
            value = "123456789RC0001"
        elif field["value_type"] == "text":
            value = "Example Capital Corporation"
        elif field["value_type"] == "date":
            value = "2025-12-31"
        else:
            assert field["value_type"] == "decimal"
            value = f"{index + 10}.25"
        values[field["field_id"]] = value
    assert len(values) == 154

    values_path = tmp_path / f"sch18-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"sch18-filled-{language}.pdf"
    filled = cli("fill", "--template", schedule, "--values", values_path,
                 "--output", output, "--form", "T2SCH18", "--edition", manifest["edition"],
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
    assert {field["field_id"]: field["value"] for field in populated["fields"]} == values


@pytest.mark.parametrize("invalid_scope", ["field_count", "excluded_path"])
def test_t2_schedule18_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    schedule = ROOT / "data/sources/t2-schedules/t2sch18-fill-19e.pdf"
    manifest = json.loads(schedule.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    scope = dict(manifest["capability_scope"])
    if invalid_scope == "field_count":
        scope["semantic_field_count"] -= 1
        error = "semantic_field_count mismatch"
    else:
        scope["excluded_xfa_paths"] = scope["excluded_xfa_paths"][:-1]
        error = "unclassified or out-of-scope controls"
    manifest["capability_scope"] = scope
    with pytest.raises(ValueError, match=error):
        ingest_pdf(schedule, manifest, tmp_path / f"bad-sch18-{invalid_scope}.sqlite")
