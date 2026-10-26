"""RC4088 GIFI definitions and written amount guidance on Schedule 125."""

import json
import sqlite3
from pathlib import Path

from cra_forms.catalog import describe_form
from cra_forms.guide_ingest import ingest_guide_html
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]
SOURCES = ROOT / "data/sources/t2-schedules"
EDITION = "T2SCH125-2023-fillable"


def test_rc4088_gifi_catalog_and_dollar_rule_cover_schedule125_bilingually(tmp_path):
    database = tmp_path / "catalog.sqlite"
    for suffix, language in (("23e", "en"), ("23f", "fr")):
        pdf = SOURCES / f"t2sch125-fill-{suffix}.pdf"
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        digest = ingest_pdf(pdf, manifest, database)["sha256"]
        source = manifest["guide_sources"][0]
        assert source["section_keys"] == ["gifi_appendix_a", "gifi_reporting_in_dollars"]
        html = ROOT / source["artifact_path"]

        appendix = ingest_guide_html(
            database, manifest, {**source, "section_key": "gifi_appendix_a"}, html,
        )
        dollars = ingest_guide_html(
            database, manifest, {**source, "section_key": "gifi_reporting_in_dollars"}, html,
        )
        assert appendix["section_key"] == "gifi_appendix_a"
        assert len(appendix["printed_identifiers"]) == 769
        assert dollars["section_heading"] == (
            "Reporting in dollars" if language == "en" else "Inscription en dollars"
        )

        contract = describe_form(database, "T2SCH125", language, EDITION)
        codes = {item["gifi_code"]: item for item in contract["gifi_codes"]}
        assert len(codes) == 769
        assert codes["1001"]["description"] == ("Cash" if language == "en" else "Encaisse")
        assert codes["1001"]["list_scope"] == "full_rc4088_appendix_a"
        assert codes["1001"]["source_sha256"] == source["sha256"]
        assert codes["2920"]["required_by_guide"] == 1
        assert codes["2920"]["required_on_schedule"] == 0
        assert next(slot for slot in contract["artifacts"][0]["gifi_row_slots"]
                    if slot["code_template_path"] is not None)["code_reference"]["list_scope"] == (
                        "full_rc4088_appendix_a"
                    )

        rule_id = f"rule:T2SCH125:{EDITION}:gifi_reporting_in_dollars"
        rule = next(item for item in contract["rules"] if item["rule_id"] == rule_id)
        assert rule["logic_status"] == "written_only"
        assert ("do not report cents" if language == "en" else "sans les cents") in rule["rule_text"]
        assert len(rule["field_targets"]) == 163
        assert {item["relationship"] for item in rule["field_targets"]} == {
            "report_actual_dollars_no_cents"
        }
        assert {item["identifier_kind"] for item in rule["field_targets"]} == {
            "gifi_amount", "gifi_amount_slot",
        }

        code_id = f"T2SCH125:{EDITION}:gifi_code_slot:non_farming_revenue-row1:0:identifier"
        amount_id = f"T2SCH125:{EDITION}:gifi_amount_slot:non_farming_revenue-row1:0:decimal"
        output = tmp_path / f"schedule125-code-{language}.pdf"
        fill_form(pdf, {code_id: "1001", amount_id: "456.75"}, output, database,
                  "T2SCH125", EDITION, language)
        lookup = read_form(output, database, "T2SCH125", EDITION, language, [code_id])["fields"][0]["gifi_code_lookup"]
        assert lookup["status"] == "matched_official_gifi_code"
        assert lookup["definition"]["description"] == ("Cash" if language == "en" else "Encaisse")
        assert digest == manifest["sha256"]

        # Both source-backed guide ingestions are replay-safe.
        ingest_guide_html(database, manifest, {**source, "section_key": "gifi_appendix_a"}, html)
        ingest_guide_html(database, manifest, {**source, "section_key": "gifi_reporting_in_dollars"}, html)
        with sqlite3.connect(database) as db:
            guide_source_id = f"RC4088:RC4088-Rev-23:{language}:{source['sha256']}"
            assert db.execute(
                "SELECT count(*) FROM gifi_code_guide_localizations "
                "WHERE guide_source_id=? AND language=?", (guide_source_id, language),
            ).fetchone()[0] == 769
            assert db.execute(
                "SELECT count(*) FROM rule_field_targets WHERE rule_id=? AND target_sha256=?",
                (rule_id, digest),
            ).fetchone()[0] == 163
