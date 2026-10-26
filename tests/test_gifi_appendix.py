"""Story: Appendix A provides full bilingual GIFI definitions for Schedule 100."""

import json
from pathlib import Path
import subprocess
import sys

from cra_forms.catalog import describe_form
from cra_forms.guide_ingest import extract_gifi_appendix_a
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]
SOURCES = ROOT / "data/sources/t2-schedules"
EDITION = "T2SCH100-2020-fillable-1998-and-later"


def test_rc4088_appendix_a_populates_bilingual_lookup_and_schedule_contract(tmp_path):
    database = tmp_path / "catalog.sqlite"
    appendix_by_language = {}
    for suffix, language in (("20e", "en"), ("20f", "fr")):
        manifest_path = (SOURCES / f"t2sch100-fill-{suffix}.manifest.json")
        manifest = json.loads(manifest_path.read_text())
        html = ROOT / manifest["guide_sources"][0]["artifact_path"]
        appendix_by_language[language] = extract_gifi_appendix_a(
            html.read_text(encoding="utf-8", errors="replace")
        )
    assert len(appendix_by_language["en"]["entries"]) == 769
    assert {item["gifi_code"] for item in appendix_by_language["en"]["entries"]} == {
        item["gifi_code"] for item in appendix_by_language["fr"]["entries"]
    }
    assert {
        item["gifi_code"] for item in appendix_by_language["en"]["entries"]
        if item["required_by_guide"]
    } == {"1787", "2920", "8237", "8242"}
    for suffix, language in (("20e", "en"), ("20f", "fr")):
        pdf = SOURCES / f"t2sch100-fill-{suffix}.pdf"
        manifest_path = pdf.with_suffix(".manifest.json")
        manifest = json.loads(manifest_path.read_text())
        ingest_pdf(pdf, manifest, database)
        source = manifest["guide_sources"][0]
        html = ROOT / source["artifact_path"]
        appendix = appendix_by_language[language]
        assert len(appendix["entries"]) == 769

        result = subprocess.run(
            [
                sys.executable, "-m", "cra_forms", "ingest-guide",
                "--manifest", str(manifest_path), "--language", language,
                "--guide-form", "RC4088", "--guide-section", "gifi_appendix_a",
                "--html", str(html), "--database", str(database),
            ],
            cwd=ROOT, check=True, capture_output=True, text=True,
        )
        response = json.loads(result.stdout)
        assert response["section_key"] == "gifi_appendix_a"
        assert len(response["printed_identifiers"]) == 769

        contract = describe_form(database, "T2SCH100", language, EDITION)
        codes = {item["gifi_code"]: item for item in contract["gifi_codes"]}
        assert sum(code["list_scope"] == "full_rc4088_appendix_a" for code in codes.values()) == 769
        assert len(codes) == 769
        assert codes["1001"]["list_scope"] == "full_rc4088_appendix_a"
        assert codes["1001"]["description"] == ("Cash" if language == "en" else "Encaisse")
        detail = codes["1001"]["detail_text"]
        assert ("bank drafts" if language == "en" else "traites bancaires") in detail
        assert codes["1001"]["source_sha256"] == source["sha256"]
        assert codes["1001"]["source_page_index"] is None
        assert codes["1001"]["printed_schedule_description"] == (
            "Cash" if language == "en" else "Encaisse"
        )
        assert {"equity", "partners_capital"} <= set(codes["3540"]["section_keys"])
        assert codes["0001"]["section_key"] == "income_statement_metadata"
        assert codes["2920"]["required_by_guide"] == 1
        assert codes["2920"]["required_on_schedule"] == 0
        assert codes["1787"]["list_scope"] == "full_rc4088_appendix_a"
        assert next(slot for slot in contract["artifacts"][0]["gifi_row_slots"]
                    if slot["code_template_path"] is not None)["code_reference"]["list_scope"] == "full_rc4088_appendix_a"

        field_code = f"T2SCH100:{EDITION}:gifi_code_slot:assets-row1:0:identifier"
        field_amount = f"T2SCH100:{EDITION}:gifi_amount_slot:assets-row1:0:decimal"
        filled = tmp_path / f"schedule-{language}.pdf"
        fill_form(pdf, {field_code: "1001", field_amount: "4500"}, filled, database,
                  "T2SCH100", EDITION, language)
        lookup = next(field for field in read_form(
            filled, database, "T2SCH100", EDITION, language, [field_code],
        )["fields"])["gifi_code_lookup"]
        assert lookup["status"] == "matched_official_gifi_code"
        assert lookup["list_scope"] == "full_rc4088_appendix_a"
        assert lookup["definition"]["detail_text"] == detail

        unknown = tmp_path / f"schedule-unknown-{language}.pdf"
        fill_form(pdf, {field_code: "0000"}, unknown, database,
                  "T2SCH100", EDITION, language)
        unmatched = read_form(unknown, database, "T2SCH100", EDITION, language, [field_code])
        assert unmatched["fields"][0]["value"] == "0000"
        assert unmatched["fields"][0]["gifi_code_lookup"]["status"] == "not_found_in_full_gifi_list"

        subprocess.run(
            [
                sys.executable, "-m", "cra_forms", "ingest-guide",
                "--manifest", str(manifest_path), "--language", language,
                "--guide-form", "RC4088", "--guide-section", "gifi_appendix_a",
                "--html", str(html), "--database", str(database),
            ],
            cwd=ROOT, check=True, capture_output=True, text=True,
        )
