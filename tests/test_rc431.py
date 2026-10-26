"""End-to-end bilingual input/output contract for CRA form RC431."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from cra_forms.ingest import ingest_pdf

ROOT = Path(__file__).parents[1]
EDITION = "RC431-2021"
FIXTURES = {
    "en": (ROOT / "data/sources/rc431/rc431-fill-21e.pdf",
           ROOT / "data/sources/rc431/rc431-fill-21e.manifest.json"),
    "fr": (ROOT / "data/sources/rc431/rc431-fill-21f.pdf",
           ROOT / "data/sources/rc431/rc431-fill-21f.manifest.json"),
}


def _cli(*args: str | Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    for name in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        env.pop(name, None)
    return subprocess.run(
        [sys.executable, "-m", "cra_forms", *map(str, args)],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )


def _synthetic_value(field: dict) -> str | bool:
    key, value_type = field["printed_identifier"], field["value_type"]
    if key == "postal_code":
        return "K1A 0B1"
    if "telephone" in key:
        return "613-555-0100"
    if key == "subsequent_review_file_number":
        return "123456789012"
    if value_type == "date":
        return "2024-12-31"
    if value_type == "decimal":
        return "1234.56"
    if value_type == "identifier":
        return "123456789RC0001"
    if value_type == "boolean":
        return True
    if value_type == "enum":
        return "yes"
    return "Synthetic value"


def test_rc431_bilingual_cli_reads_fills_and_reads_back_every_mapped_input(tmp_path):
    database = tmp_path / "rc431.sqlite"
    contracts = {}
    for language, (pdf, manifest_path) in FIXTURES.items():
        ingest = _cli("ingest", "--manifest", manifest_path, "--pdf", pdf,
                      "--database", database)
        assert ingest.returncode == 0, ingest.stderr
        result = json.loads(ingest.stdout)
        assert result["sha256"] == json.loads(manifest_path.read_text())["sha256"]
        assert result["read_ready"] is True
        assert result["fill_ready"] is True

        described = _cli("describe", "--form", "RC431", "--edition", EDITION,
                         "--language", language, "--database", database)
        assert described.returncode == 0, described.stderr
        contracts[language] = json.loads(described.stdout)
        contract = contracts[language]
        fields = contract["semantic_fields"]
        assert len(fields) == 43
        assert all(field["widgets"] for field in fields)
        assert {field["field_id"] for field in fields} == {
            f["field_id"] for f in contracts.get("en", contract)["semantic_fields"]
        }
        artifact = contract["artifacts"][0]
        assert artifact["read_status"] == artifact["fill_status"] == "supported"
        assert artifact["coverage"]["counts"]["normalized_widgets"] == 45
        assert artifact["coverage"]["counts"]["unmapped_widgets"] == 5
        assert artifact["coverage"]["counts"]["unclassified_widgets"] == 0
        assert artifact["coverage"]["counts"]["unresolved_xfa_fields"] == 11

        blank = _cli("read", "--pdf", pdf, "--database", database)
        assert blank.returncode == 0, blank.stderr
        blank_contract = json.loads(blank.stdout)
        assert blank_contract["document"]["form_id"] == "RC431"
        assert blank_contract["document"]["language"] == language
        assert len(blank_contract["fields"]) == 43
        assert all(
            field["value_status"] == ("present" if field["value_type"] == "boolean" else "blank")
            for field in blank_contract["fields"]
        )
        assert all(
            field["value"] is False for field in blank_contract["fields"]
            if field["value_type"] == "boolean"
        )
        blank_first_amount = next(
            field for field in blank_contract["fields"]
            if field["printed_identifier"] == "statute_barred_credit_amount"
            and field["occurrence"] == 0
        )
        assert blank_first_amount["value"] is None

        values = {field["field_id"]: _synthetic_value(field) for field in fields}
        zero_field = next(
            field for field in fields
            if field["printed_identifier"] == "statute_barred_credit_amount"
            and field["occurrence"] == 0
        )
        values[zero_field["field_id"]] = "0"
        values_file = tmp_path / f"rc431-{language}-values.json"
        values_file.write_text(json.dumps(values), encoding="utf-8")
        output_pdf = tmp_path / f"rc431-{language}-filled.pdf"
        fill = _cli("fill", "--template", pdf, "--values", values_file,
                    "--output", output_pdf, "--form", "RC431", "--edition", EDITION,
                    "--language", language, "--database", database)
        assert fill.returncode == 0, fill.stderr
        fill_contract = json.loads(fill.stdout)
        assert fill_contract["status"] == "written_with_readback"
        assert set(fill_contract["written"]) == set(values)

        readback = _cli("read", "--pdf", output_pdf, "--database", database)
        assert readback.returncode == 0, readback.stderr
        read_contract = json.loads(readback.stdout)
        observed = {field["field_id"]: field for field in read_contract["fields"]}
        assert len(observed) == 43
        for field_id, expected in values.items():
            assert observed[field_id]["value"] == expected, (
                language, field_id, expected, observed[field_id]
            )
        assert observed[zero_field["field_id"]]["value_status"] == "present"
        assert read_contract["issues"] == []


@pytest.mark.parametrize("language", ["en", "fr"])
def test_rc431_capability_scope_rejects_manifest_drift(tmp_path, language):
    pdf, manifest_path = FIXTURES[language]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["capability_scope"] = dict(manifest["capability_scope"])
    manifest["capability_scope"]["semantic_field_count"] -= 1
    with pytest.raises(ValueError, match="semantic_field_count mismatch"):
        ingest_pdf(pdf, manifest, tmp_path / f"rc431-drift-{language}.sqlite")
