"""Package-level synthetic output includes fill/readback and unresolved inputs."""

import hashlib
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from cra_forms.ingest import ingest_pdf
from cra_forms.catalog import describe_form
from cra_forms.package_runtime import fill_package
from cra_forms.runtime import fill_form, read_form

ROOT = Path(__file__).parents[1]


def test_mapping_fingerprint_tracks_catalog_normalization_version(tmp_path):
    from cra_forms.runtime import _mapping_sha256

    database = tmp_path / "catalog.sqlite"
    _pdf, manifest = _ingest(database, "data/sources/t2/t2-fill-26e.pdf")
    with sqlite3.connect(database) as db:
        artifact_hash = db.execute(
            "SELECT sha256 FROM artifacts WHERE edition_id=? AND language='en'",
            (manifest["edition"],),
        ).fetchone()[0]
    before = _mapping_sha256(database, artifact_hash, manifest["edition"], "en")
    with sqlite3.connect(database) as db:
        db.execute(
            "UPDATE semantic_fields SET method_version='test-mapping-version' "
            "WHERE edition_id=? AND field_id=(SELECT field_id FROM semantic_fields "
            "WHERE edition_id=? ORDER BY field_id LIMIT 1)",
            (manifest["edition"], manifest["edition"]),
        )
        db.commit()
    after = _mapping_sha256(database, artifact_hash, manifest["edition"], "en")
    assert before != after


def _ingest(database, relative):
    pdf = ROOT / relative
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    ingest_pdf(pdf, manifest, database)
    return pdf, manifest


def test_package_fill_reports_bilingual_t1_t2_output_and_unresolved_dependencies(tmp_path):
    database = tmp_path / "catalog.sqlite"
    fixtures = {
        ("T1", "en"): "data/sources/t1-ontario/5006-r-fill-25e.pdf",
        ("T1", "fr"): "data/sources/t1-ontario/5006-r-fill-25f.pdf",
        ("T2", "en"): "data/sources/t2/t2-fill-26e.pdf",
        ("T2", "fr"): "data/sources/t2/t2-fill-26f.pdf",
    }
    ingested = {key: _ingest(database, path) for key, path in fixtures.items()}
    for language, suffix in (("en", "e"), ("fr", "f")):
        _ingest(database, f"data/sources/t4/t4-fill-25{suffix}.pdf")
    result_schema = json.loads(
        (ROOT / "specs/schemas/package-fill-result.schema.json").read_text(encoding="utf-8")
    )
    result_validator = Draft202012Validator(result_schema)

    cases = [
        ("T1", "en", "5006-R:5006-R-2025-Ontario:line:10130:0:decimal", "725.50", "T4"),
            ("T1", "en", "5006-R:5006-R-2025-Ontario:field_key:province_of_residence_dec31:0:enum", "ON", "T4"),
            ("T1", "fr", "5006-R:5006-R-2025-Ontario:field_key:province_of_residence_dec31:0:enum", "ON", "T4"),
        ("T2", "en", "T2:T2-2025-and-later-2026-05-04:line:011:0:text", "123 Example Street", "T2SCH100"),
        ("T2", "fr", "T2:T2-2025-and-later-2026-05-04:line:011:0:text", "123 Rue Exemple", "T2SCH100"),
        ("T2", "en", "T2:T2-2025-and-later-2026-05-04:line:060:0:date", "2025-01-01", "T2SCH100"),
        ("T2", "fr", "T2:T2-2025-and-later-2026-05-04:line:060:0:date", "2025-01-01", "T2SCH100"),
    ]
    for index, (family, language, field_id, value, expected_dependency) in enumerate(cases):
        template, manifest = ingested[(family, language)]
        output = tmp_path / f"{family}-{language}-{index}-filled.pdf"
        report = fill_package(database, {
            "form_id": manifest["form_id"],
            "edition_id": manifest["edition"],
            "language": language,
            "template": str(template),
            "output": str(output),
            "context": {"tax_year": 2025} if family == "T1" else {"fiscal_period_end": "2025-12-31"},
            "values": {field_id: value},
        })

        assert output.is_file()
        assert report["operation"] == "fill_package"
        assert report["status"] == "partial_package_filled"
        result_validator.validate(report)
        assert report["applicability_status"] == "not_evaluated"
        assert report["tax_validation_status"] == "not_implemented"
        assert report["generated_documents"][0]["written"] == [field_id]
        assert report["generated_documents"][0]["readback"] == {field_id: value}
        accounting = report["generated_documents"][0]["field_accounting"]
        assert accounting["written"] == [field_id]
        assert field_id not in accounting["omitted"]
        assert accounting["rejected"] == [] and accounting["unknown"] == []
        assert set(accounting["read_only"]) <= set(accounting["omitted"])
        assert set(accounting["unsupported"]) <= set(accounting["omitted"])
        assert len(report["generated_documents"][0]["sha256"]) == 64
        generated = report["generated_documents"][0]
        assert generated["template_sha256"] == hashlib.sha256(ingested[(family, language)][0].read_bytes()).hexdigest()
        assert len(generated["mapping_sha256"]) == 64
        assert generated["sha256"] == hashlib.sha256(Path(generated["path"]).read_bytes()).hexdigest()
        assert report["generated_documents"][0]["appearance_status"] == "unverified"
        dependency = next(
            item for item in report["dependencies"]
            if item["target_form_id_candidate"] == expected_dependency
        )
        assert dependency["applicability_status"] == "not_evaluated"


def test_fill_package_cli_and_request_result_schemas(tmp_path):
    database = tmp_path / "catalog.sqlite"
    template, manifest = _ingest(database, "data/sources/t2/t2-fill-26e.pdf")
    request_path = tmp_path / "request.json"
    output = tmp_path / "cli-t2-filled.pdf"
    request_path.write_text(json.dumps({
        "form_id": "T2",
        "edition_id": manifest["edition"],
        "language": "en",
        "template": str(template),
        "output": str(output),
        "values": {"T2:T2-2025-and-later-2026-05-04:line:011:0:text": "Agent Street"},
    }), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-package", "--request", str(request_path), "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    contract = json.loads(result.stdout)
    assert contract["operation"] == "fill_package"
    assert contract["generated_documents"][0]["readback"]["T2:T2-2025-and-later-2026-05-04:line:011:0:text"] == "Agent Street"
    package_accounting = contract["generated_documents"][0]["field_accounting"]
    assert package_accounting["written"] == contract["generated_documents"][0]["written"]
    assert package_accounting["rejected"] == package_accounting["unknown"] == []

    request_schema = json.loads((ROOT / "specs/schemas/package-fill-request.schema.json").read_text())
    result_schema = json.loads((ROOT / "specs/schemas/package-fill-result.schema.json").read_text())
    packaged_request_schema = json.loads((ROOT / "cra_forms/schemas/package-fill-request.schema.json").read_text())
    packaged_result_schema = json.loads((ROOT / "cra_forms/schemas/package-fill-result.schema.json").read_text())
    example_request = json.loads((ROOT / "specs/examples/t2-fill-request.en.json").read_text())
    assert packaged_request_schema == request_schema
    assert packaged_result_schema == result_schema
    Draft202012Validator(result_schema).validate(contract)
    assert set(request_schema["required"]) <= json.loads(request_path.read_text()).keys()
    assert set(request_schema["required"]) <= example_request.keys()
    assert result_schema["properties"]["operation"]["const"] == contract["operation"]
    assert result_schema["properties"]["contract_version"]["const"] == contract["contract_version"] == "2"
    schedule_values_schema = request_schema["properties"]["schedule_outputs"]["items"]["properties"]["values"]
    assert schedule_values_schema["additionalProperties"]["type"] == ["string", "boolean"]
    assert request_schema["properties"]["values"]["additionalProperties"]["type"] == ["string", "boolean"]

    invalid_output = tmp_path / "invalid-request.pdf"
    with pytest.raises(ValueError, match="unsupported keys"):
        fill_package(database, {
            "form_id": "T2",
            "edition_id": manifest["edition"],
            "language": "en",
            "template": str(template),
            "output": str(invalid_output),
            "values": {"T2:T2-2025-and-later-2026-05-04:line:011:0:text": "value"},
            "typo": True,
        })
    assert not invalid_output.exists()

    with pytest.raises(ValueError, match="does not match schema"):
        fill_package(database, {
            "form_id": "T2",
            "edition_id": manifest["edition"],
            "language": "en",
            "template": str(template),
            "output": str(invalid_output),
            "values": {"T2:T2-2025-and-later-2026-05-04:line:011:0:text": 123},
        })
    assert not invalid_output.exists()


@pytest.mark.parametrize(("language", "t2_suffix", "schedule_suffix", "address"), [
    ("en", "e", "20e", "Corporation Road"),
    ("fr", "f", "20f", "Rue de la société"),
])
def test_t2_package_generates_return_and_explicit_schedule_output(tmp_path, language, t2_suffix, schedule_suffix, address):
    database = tmp_path / f"{language}.sqlite"
    t2, t2_manifest = _ingest(database, f"data/sources/t2/t2-fill-26{t2_suffix}.pdf")
    schedule, schedule_manifest = _ingest(
        database, f"data/sources/t2-schedules/t2sch100-fill-{schedule_suffix}.pdf"
    )
    contract = describe_form(database, "T2SCH100", language, schedule_manifest["edition"])
    fields = contract["semantic_fields"]
    writable = [field for field in fields if field.get("access") != "readOnly"]
    assert len(fields) == 221
    assert len(writable) == 220
    assert sum(field.get("access") == "readOnly" for field in fields) == 1
    return_id = f"T2:{t2_manifest['edition']}:line:011:0:text"
    corporation_type_id = f"T2:{t2_manifest['edition']}:line:040:0:enum"
    schedule_id = f"T2SCH100:{schedule_manifest['edition']}:gifi_amount:2599:0:decimal"
    dynamic_code_id = f"T2SCH100:{schedule_manifest['edition']}:gifi_code_slot:assets-row1:0:identifier"
    dynamic_amount_id = f"T2SCH100:{schedule_manifest['edition']}:gifi_amount_slot:assets-row1:0:decimal"
    schedule_values = {}
    for index, field in enumerate(writable):
        if field["value_type"] == "decimal":
            value = f"{index + 1}.43"
        elif field["value_type"] == "identifier":
            value = "1234"
        elif field["value_type"] == "text":
            value = {
                "business_number": "123456789RC0001",
                "corporation_name": "Northwind Example Ltd.",
                "fiscal_period_end": "20251231",
            }[field["identifier_kind"]]
        else:
            raise AssertionError(f"unexpected writable Schedule 100 type: {field['value_type']}")
        schedule_values[field["field_id"]] = value
    schedule_values[schedule_id] = "98765.43"
    schedule_values[dynamic_code_id] = "1234"
    schedule_values[dynamic_amount_id] = "2500.75"
    return_output = tmp_path / f"t2-{language}.pdf"
    schedule_output = tmp_path / f"t2sch100-{language}.pdf"
    report = fill_package(database, {
        "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
        "template": str(t2), "output": str(return_output),
        "context": {"fiscal_period_end": "2025-12-31"},
        "values": {return_id: address, corporation_type_id: "2"},
        "schedule_outputs": [{
            "form_id": "T2SCH100", "edition_id": schedule_manifest["edition"],
            "language": language, "template": str(schedule), "output": str(schedule_output),
            "values": schedule_values,
        }],
    })
    assert return_output.is_file() and schedule_output.is_file()
    assert [(doc["form_id"], doc["role"]) for doc in report["generated_documents"]] == [
        ("T2", "return"), ("T2SCH100", "schedule")
    ]
    assert report["generated_documents"][0]["readback"] == {
        return_id: address, corporation_type_id: "2",
    }
    assert report["generated_documents"][1]["readback"] == schedule_values
    assert set(report["generated_documents"][1]["written"]) == set(schedule_values)
    assert all(doc["status"] == "written_with_readback" for doc in report["generated_documents"])


@pytest.mark.parametrize(("language", "t2_suffix", "schedule_suffix"), [("en", "e", "25e"), ("fr", "f", "25f")])
def test_t2_package_generates_return_and_all_schedule1_tax_fields(tmp_path, language, t2_suffix, schedule_suffix):
    database = tmp_path / f"t2sch1-package-{language}.sqlite"
    t2, t2_manifest = _ingest(database, f"data/sources/t2/t2-fill-26{t2_suffix}.pdf")
    schedule, schedule_manifest = _ingest(
        database, f"data/sources/t2-schedules/t2sch1-fill-{schedule_suffix}.pdf"
    )
    schedule_contract = describe_form(database, "T2SCH1", language, schedule_manifest["edition"])
    fields = [
        field for field in schedule_contract["semantic_fields"]
        if field["value_type"] in {"decimal", "text"}
        and field["binding_status"] == "candidate_acroform_only"
    ]
    assert len(fields) == 145
    schedule_values = {}
    for index, field in enumerate(fields):
        if field["value_type"] == "decimal":
            value = f"{index + 1}.37"
        else:
            value = {
                "business_number": "123456789RC0001",
                "corporation_name": "Northwind Example Ltd.",
                "fiscal_period_end": "20251231",
                "line": f"Item {index + 1}",
            }[field["identifier_kind"]]
        schedule_values[field["field_id"]] = value

    return_field = f"T2:{t2_manifest['edition']}:line:011:0:text"
    return_output = tmp_path / f"t2sch1-package-return-{language}.pdf"
    schedule_output = tmp_path / f"t2sch1-package-schedule-{language}.pdf"
    report = fill_package(database, {
        "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
        "template": str(t2), "output": str(return_output),
        "context": {"fiscal_period_end": "2025-12-31"},
        "values": {return_field: "123 Package Street"},
        "schedule_outputs": [{
            "form_id": "T2SCH1", "edition_id": schedule_manifest["edition"],
            "language": language, "template": str(schedule), "output": str(schedule_output),
            "values": schedule_values,
        }],
    })
    assert return_output.is_file() and schedule_output.is_file()
    assert [(doc["form_id"], doc["role"]) for doc in report["generated_documents"]] == [
        ("T2", "return"), ("T2SCH1", "schedule")
    ]
    assert report["generated_documents"][0]["readback"] == {return_field: "123 Package Street"}
    assert report["generated_documents"][1]["readback"] == schedule_values
    assert set(report["generated_documents"][1]["written"]) == set(schedule_values)
    assert all(doc["status"] == "written_with_readback" for doc in report["generated_documents"])
    dependency = next(item for item in report["dependencies"] if item["target_form_id_candidate"] == "T2SCH1")
    assert dependency["target_form_id"] == "T2SCH1"
    assert dependency["catalog_status"] == "catalogued"


@pytest.mark.parametrize(("language", "t2_suffix", "schedule_suffix"), [
    ("en", "e", "23e"),
    ("fr", "f", "23f"),
])
def test_t2_package_generates_return_and_all_schedule125_writable_fields(
    tmp_path, language, t2_suffix, schedule_suffix
):
    """Package fill must handle every writable Schedule 125 contract field."""
    database = tmp_path / f"t2sch125-all-package-{language}.sqlite"
    t2, t2_manifest = _ingest(database, f"data/sources/t2/t2-fill-26{t2_suffix}.pdf")
    schedule, schedule_manifest = _ingest(
        database, f"data/sources/t2-schedules/t2sch125-fill-{schedule_suffix}.pdf"
    )
    contract = describe_form(database, "T2SCH125", language, schedule_manifest["edition"])
    fields = contract["semantic_fields"]
    writable = [field for field in fields if field.get("access") != "readOnly"]
    assert len(fields) == 321
    assert len(writable) == 314
    assert sum(field.get("access") == "readOnly" for field in fields) == 7

    schedule_values = {}
    for index, field in enumerate(writable):
        field_id = field["field_id"]
        if field["value_type"] == "decimal":
            value = f"{index + 1}.25"
        elif field["value_type"] == "identifier":
            # GIFI row codes are strings. Keep them four digits and use one
            # official code that is stable across the bilingual contracts.
            value = "8000"
        elif field["value_type"] == "text":
            value = {
                "business_number": "123456789RC0001",
                "corporation_name": "Northwind Example Ltd.",
                "fiscal_period_end": "20251231",
                "0001": "Northwind Trading",
                "0002": "Consulting",
            }[field["printed_identifier"]]
        else:
            raise AssertionError(f"unexpected writable Schedule 125 type: {field['value_type']}")
        schedule_values[field_id] = value

    return_field = f"T2:{t2_manifest['edition']}:line:011:0:text"
    return_output = tmp_path / f"t2sch125-all-return-{language}.pdf"
    schedule_output = tmp_path / f"t2sch125-all-schedule-{language}.pdf"
    report = fill_package(database, {
        "form_id": "T2", "edition_id": t2_manifest["edition"], "language": language,
        "template": str(t2), "output": str(return_output),
        "context": {"fiscal_period_end": "2025-12-31"},
        "values": {return_field: "Schedule 125 package roundtrip"},
        "schedule_outputs": [{
            "form_id": "T2SCH125", "edition_id": schedule_manifest["edition"],
            "language": language, "template": str(schedule), "output": str(schedule_output),
            "values": schedule_values,
        }],
    })
    assert return_output.is_file() and schedule_output.is_file()
    generated = report["generated_documents"]
    assert [(doc["form_id"], doc["role"]) for doc in generated] == [
        ("T2", "return"), ("T2SCH125", "schedule")
    ]
    assert generated[0]["readback"] == {return_field: "Schedule 125 package roundtrip"}
    assert generated[1]["readback"] == schedule_values
    assert set(generated[1]["written"]) == set(schedule_values)
    assert generated[1]["status"] == "written_with_readback"
    dependency = next(
        item for item in report["dependencies"]
        if item["target_form_id_candidate"] == "T2SCH125"
    )
    assert dependency["target_form_id"] == "T2SCH125"
    assert dependency["catalog_status"] == "catalogued"


@pytest.mark.parametrize(("language", "t1_suffix", "schedule_suffix"), [
    ("en", "25e", "25e"),
    ("fr", "25f", "25f"),
])
def test_t1_package_generates_return_and_schedule3_output(tmp_path, language, t1_suffix, schedule_suffix):
    database = tmp_path / f"t1-{language}.sqlite"
    t1, t1_manifest = _ingest(database, f"data/sources/t1-ontario/5006-r-fill-{t1_suffix}.pdf")
    schedule, schedule_manifest = _ingest(
        database, f"data/sources/t1-ontario/5000-s3-fill-{schedule_suffix}.pdf"
    )
    return_id = f"5006-R:{t1_manifest['edition']}:line:10100:0:decimal"
    foreign_property_id = f"5006-R:{t1_manifest['edition']}:line:26600:0:enum"
    identity_values = {
        f"5006-R:{t1_manifest['edition']}:field_key:{key}:0:"
        f"{'identifier' if key.endswith('_tax_identifier') else 'enum' if key.endswith('_province') or key in {'province_of_residence_dec31', 'business_jurisdictions', 'marital_status', 'correspondence_language'} else 'text'}": value
        for key, value in {
            "taxpayer_email": "agent@example.ca",
            "taxpayer_city": "Ottawa",
            "taxpayer_first_name": "Avery",
            "taxpayer_last_name": "Example",
            "taxpayer_mailing_address": "123 Example Street",
            "taxpayer_po_box": "PO Box 456",
            "taxpayer_rural_route": "RR 2",
            "taxpayer_postal_code": "K1A0B1",
            "taxpayer_date_of_birth": "19900102",
            "taxpayer_tax_identifier": "012345678",
            "spouse_tax_identifier": "087654321",
            "province_of_residence_dec31": "ON",
            "mailing_address_province": "8" if language == "fr" else "ON",
            "current_residence_province": "BC",
            "business_jurisdictions": "1",
            "marital_status": "2",
            "correspondence_language": "fr" if language == "en" else "en",
            "spouse_first_name": "Jordan",
        }.items()
    }
    schedule_contract = describe_form(database, "5000-S3", language, schedule_manifest["edition"])
    schedule_fields = {
        field["printed_identifier"]: field
        for field in schedule_contract["semantic_fields"]
        if field["identifier_kind"] == "line_column"
    }
    schedule_values = {}
    special_years = {"6.1": "2020", "7.1": "2023"}
    if language == "fr":
        special_years["5.1"] = "2021"
    for line in range(1, 11):
        identifier = f"{line}.1"
        schedule_values[schedule_fields[identifier]["field_id"]] = special_years.get(
            identifier, str(2015 + line)
        )
        for column in range(2, 5):
            identifier = f"{line}.{column}"
            value = "1234.56" if identifier == "1.2" else f"{line * 100 + column}.25"
            schedule_values[schedule_fields[identifier]["field_id"]] = value
    return_output = tmp_path / f"t1-{language}-return.pdf"
    schedule_output = tmp_path / f"t1-{language}-schedule3.pdf"
    discovery_crawl = json.loads(
        (ROOT / f"specs/evidence/discovery-t1-on-crawl-{language}.json").read_text(encoding="utf-8")
    )

    report = fill_package(database, {
        "form_id": "5006-R", "edition_id": t1_manifest["edition"], "language": language,
        "template": str(t1), "output": str(return_output),
        "context": {"tax_year": 2025, "province": "ON"},
        "discovery_crawl": discovery_crawl,
        "values": {return_id: "4321.09", foreign_property_id: "yes", **identity_values},
        "schedule_outputs": [{
            "form_id": "5000-S3", "edition_id": schedule_manifest["edition"],
            "artifact_sha256": schedule_manifest["sha256"],
            "language": language, "template": str(schedule), "output": str(schedule_output),
            "values": schedule_values,
        }],
    })

    assert return_output.is_file() and schedule_output.is_file()
    assert [(doc["form_id"], doc["role"]) for doc in report["generated_documents"]] == [
        ("5006-R", "return"), ("5000-S3", "schedule")
    ]
    assert report["generated_documents"][0]["readback"] == {
        return_id: "4321.09", foreign_property_id: "yes", **identity_values
    }
    assert report["generated_documents"][1]["readback"] == schedule_values
    assert all(doc["status"] == "written_with_readback" for doc in report["generated_documents"])


@pytest.mark.parametrize(("language", "suffix"), [("en", "25e"), ("fr", "25f")])
def test_t1_package_generates_ontario_return_and_provincial_schedule(tmp_path, language, suffix):
    database = tmp_path / f"t1-ontario-{language}.sqlite"
    return_pdf, return_manifest = _ingest(
        database, f"data/sources/t1-ontario/5006-r-fill-{suffix}.pdf"
    )
    schedule_pdf, schedule_manifest = _ingest(
        database, f"data/sources/t1-ontario/5006-c-fill-{suffix}.pdf"
    )
    return_field = f"5006-R:{return_manifest['edition']}:line:10100:0:decimal"
    schedule_field = f"5006-C:{schedule_manifest['edition']}:line:12:0:decimal"
    return_output = tmp_path / f"t1-return-{language}.pdf"
    schedule_output = tmp_path / f"t1-5006c-{language}.pdf"
    discovery_crawl = json.loads(
        (ROOT / f"specs/evidence/discovery-t1-on-crawl-{language}.json").read_text(encoding="utf-8")
    )

    report = fill_package(database, {
        "form_id": "5006-R", "edition_id": return_manifest["edition"],
        "language": language, "template": str(return_pdf), "output": str(return_output),
        "context": {"tax_year": 2025, "province": "ON"},
        "discovery_crawl": discovery_crawl,
        "values": {return_field: "4321.09"},
        "schedule_outputs": [{
            "form_id": "5006-C", "edition_id": schedule_manifest["edition"],
            "artifact_sha256": schedule_manifest["sha256"], "language": language,
            "template": str(schedule_pdf), "output": str(schedule_output),
            "values": {schedule_field: "1234.56"},
        }],
    })

    assert return_output.is_file() and schedule_output.is_file()
    documents = report["generated_documents"]
    assert [(item["form_id"], item["role"]) for item in documents] == [
        ("5006-R", "return"), ("5006-C", "schedule")
    ]
    assert documents[0]["readback"] == {return_field: "4321.09"}
    assert documents[1]["readback"] == {schedule_field: "1234.56"}
    assert all(item["status"] == "written_with_readback" for item in documents)


def test_fill_package_rejects_unsourced_schedule_and_preserves_existing_primary_output(tmp_path):
    database = tmp_path / "catalog.sqlite"
    t2, manifest = _ingest(database, "data/sources/t2/t2-fill-26e.pdf")
    output = tmp_path / "return.pdf"
    output.write_bytes(b"existing destination")
    schedule_output = tmp_path / "schedule.pdf"
    with pytest.raises(ValueError, match="not a catalogued dependency"):
        fill_package(database, {
            "form_id": "T2", "edition_id": manifest["edition"], "language": "en",
            "template": str(t2), "output": str(output),
            "values": {f"T2:{manifest['edition']}:line:011:0:text": "Example"},
            "schedule_outputs": [{
                "form_id": "T2SCH141", "edition_id": "missing", "language": "en",
                "template": "missing.pdf", "output": str(schedule_output), "values": {"x": "1"},
            }],
        })
    assert output.read_bytes() == b"existing destination"
    assert not schedule_output.exists()


def test_fill_package_never_overwrites_a_supporting_input_pdf(tmp_path):
    database = tmp_path / "catalog.sqlite"
    t1, t1_manifest = _ingest(database, "data/sources/t1-ontario/5006-r-fill-25e.pdf")
    t4, t4_manifest = _ingest(database, "data/sources/t4/t4-fill-25e.pdf")
    supporting_pdf = tmp_path / "completed-t4.pdf"
    t4_field_id = f"T4:{t4_manifest['edition']}:box:14:0:decimal"
    fill_form(t4, {t4_field_id: "4321.09"}, supporting_pdf, database, "T4", t4_manifest["edition"], "en")
    original_supporting_pdf = supporting_pdf.read_bytes()

    with pytest.raises(ValueError, match="must not overwrite source templates"):
        fill_package(database, {
            "form_id": "5006-R", "edition_id": t1_manifest["edition"], "language": "en",
            "template": str(t1), "output": str(supporting_pdf),
            "context": {"tax_year": 2025, "province": "ON"},
            "values": {f"5006-R:{t1_manifest['edition']}:line:10100:0:decimal": "4321.09"},
            "supporting_documents": [{
                "document_id": "employment-slip", "form_id": "T4",
                "edition_id": t4_manifest["edition"], "language": "en",
                "template": str(supporting_pdf), "field_ids": [t4_field_id],
                "artifact_sha256": t4_manifest["sha256"],
            }],
        })

    assert supporting_pdf.read_bytes() == original_supporting_pdf
    assert not list(tmp_path.glob(".*.stage"))


def test_fill_package_restores_all_destinations_when_later_output_install_fails(tmp_path, monkeypatch):
    import cra_forms.package_runtime as package_runtime

    database = tmp_path / "catalog.sqlite"
    t1, t1_manifest = _ingest(database, "data/sources/t1-ontario/5006-r-fill-25e.pdf")
    schedule, schedule_manifest = _ingest(database, "data/sources/t1-ontario/5000-s3-fill-25e.pdf")
    return_output = tmp_path / "return.pdf"
    schedule_output = tmp_path / "schedule.pdf"
    original_return = b"previous return output"
    return_output.write_bytes(original_return)
    return_id = f"5006-R:{t1_manifest['edition']}:line:10100:0:decimal"
    schedule_id = f"5000-S3:{schedule_manifest['edition']}:line_column:1.2:0:decimal"
    real_replace = package_runtime.os.replace
    install_attempts = 0

    def fail_second_install(source, destination):
        nonlocal install_attempts
        if str(source).endswith(".stage"):
            install_attempts += 1
            if install_attempts == 2:
                raise OSError("injected later output install failure")
        return real_replace(source, destination)

    monkeypatch.setattr(package_runtime.os, "replace", fail_second_install)
    with pytest.raises(OSError, match="injected later output install failure"):
        fill_package(database, {
            "form_id": "5006-R", "edition_id": t1_manifest["edition"], "language": "en",
            "template": str(t1), "output": str(return_output),
            "discovery_crawl": json.loads(
                (ROOT / "specs/evidence/discovery-t1-on-crawl-en.json").read_text(encoding="utf-8")
            ),
            "values": {return_id: "4321.09"},
            "schedule_outputs": [{
                "form_id": "5000-S3", "edition_id": schedule_manifest["edition"],
                "artifact_sha256": schedule_manifest["sha256"], "language": "en",
                "template": str(schedule), "output": str(schedule_output),
                "values": {schedule_id: "1234.56"},
            }],
        })

    assert return_output.read_bytes() == original_return
    assert not schedule_output.exists()
    assert not list(tmp_path.glob(".*.stage"))


def test_package_fill_reads_supporting_t4_and_copies_selected_value_into_t1(tmp_path):
    database = tmp_path / "catalog.sqlite"
    for language, suffix in (("en", "e"), ("fr", "f")):
        t1_pdf, t1_manifest = _ingest(database, f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf")
        t4_pdf, t4_manifest = _ingest(database, f"data/sources/t4/t4-fill-25{suffix}.pdf")
        t4_field_id = f"T4:{t4_manifest['edition']}:box:14:0:decimal"
        t4_filled = tmp_path / f"source-t4-{language}.pdf"
        fill_form(
            t4_pdf, {t4_field_id: "4321.09"}, t4_filled, database,
            "T4", t4_manifest["edition"], language,
        )
        t1_field_id = f"5006-R:{t1_manifest['edition']}:line:10100:0:decimal"
        t1_output = tmp_path / f"package-t1-{language}.pdf"
        report = fill_package(database, {
            "form_id": "5006-R",
            "edition_id": t1_manifest["edition"],
            "language": language,
            "template": str(t1_pdf),
            "output": str(t1_output),
            "supporting_documents": [{
                "document_id": "employment-slip",
                "form_id": "T4",
                "edition_id": t4_manifest["edition"],
                "language": language,
                "template": str(t4_filled),
                "field_ids": [t4_field_id],
            }],
            "transfers": [{
                "source_document_id": "employment-slip",
                "source_field_id": t4_field_id,
                "target_field_id": t1_field_id,
            }],
        })
        result_schema = json.loads((ROOT / "specs/schemas/package-fill-result.schema.json").read_text(encoding="utf-8"))
        Draft202012Validator(result_schema).validate(report)
        assert report["source_documents"][0]["readback"] == {t4_field_id: "4321.09"}
        assert report["transfers"][0]["status"] == "copied"
        assert report["transfers"][0]["value"] == "4321.09"
        reference = report["transfers"][0]["reference"]
        assert reference["artifact_sha256"] == t1_manifest["sha256"]
        assert reference["language"] == language
        assert reference["relationship"] == "supported_by"
        assert reference["assertion_template_path"]
        assert reference["target_form_id"] == "T4"
        assert reference["target_identifier"] == "14"
        assert reference["target_identifier_kind"] == "box"
        assert "14" in reference["evidence_text"]
        assert report["generated_documents"][0]["readback"] == {t1_field_id: "4321.09"}
        assert read_form(
            t1_output, database, "5006-R", t1_manifest["edition"], language, [t1_field_id]
        )["fields"][0]["value"] == "4321.09"

        unsupported_target = f"5006-R:{t1_manifest['edition']}:line:10130:0:decimal"
        # A textual mention in a candidate relation is not a verified direct
        # transfer. Only reviewed `supported_by` references can authorize copy.
        with sqlite3.connect(database) as db:
            source_path = db.execute(
                "SELECT template_path FROM field_bindings WHERE sha256=? AND field_id=?",
                (t1_manifest["sha256"], unsupported_target),
            ).fetchone()[0]
            db.execute(
                "INSERT INTO field_references(sha256, source_template_path, source_identifier, "
                "target_form_id, target_identifier, target_identifier_kind, language, relationship, evidence_text) "
                "VALUES (?, ?, '10130', 'T4', '14', 'box', ?, 'label_mentions_return_line', 'candidate text')",
                (t1_manifest["sha256"], source_path, language),
            )
            db.commit()
        rejected_output = tmp_path / f"rejected-transfer-{language}.pdf"
        with pytest.raises(ValueError, match="sourced field cross-reference"):
            fill_package(database, {
                "form_id": "5006-R",
                "edition_id": t1_manifest["edition"],
                "language": language,
                "template": str(t1_pdf),
                "output": str(rejected_output),
                "supporting_documents": [{
                    "document_id": "employment-slip",
                    "form_id": "T4",
                    "edition_id": t4_manifest["edition"],
                    "language": language,
                    "template": str(t4_filled),
                    "field_ids": [t4_field_id],
                }],
                "transfers": [{
                    "source_document_id": "employment-slip",
                    "source_field_id": t4_field_id,
                    "target_field_id": unsupported_target,
                }],
            })
        assert not rejected_output.exists()


def test_package_fill_resolves_t4a_box034_inside_a_repeating_code_amount_row(tmp_path):
    database = tmp_path / "catalog.sqlite"
    for language, suffix in (("en", "e"), ("fr", "f")):
        t1_pdf, t1_manifest = _ingest(database, f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf")
        t4a_pdf, t4a_manifest = _ingest(database, f"data/sources/t4a/t4a-fill-25{suffix}.pdf")
        contract = describe_form(database, "T4A", language, t4a_manifest["edition"])
        assert len(contract["semantic_fields"]) == 40
        box015_choices = [
            field for field in contract["semantic_fields"] if field["value_type"] == "enum"
        ]
        assert len(box015_choices) == 1
        box015 = box015_choices[0]
        assert box015["printed_identifier"] == "015"
        assert {option["option_value"]: option["option_label"] for option in box015["options"]} == {
            "": "Select" if language == "en" else "Choisir",
            "1": (
                "Not eligible to access any dental care insurance or coverage of dental services of any kind"
                if language == "en" else
                "Ne peut accéder à aucune assurance de soins dentaires ni à la couverture de tous services dentaire"
            ),
            "2": "Payee only" if language == "en" else "Bénéficiaire",
            "3": "Payee, spouse and dependent children" if language == "en" else "Bénéficiaire, conjoint et enfants à charge",
            "4": "Payee and their spouse" if language == "en" else "Bénéficiaire et son conjoint",
            "5": "Payee and their dependent children" if language == "en" else "Bénéficiaire et ses enfants à charge",
        }
        assert {option["mapping_status"] for option in box015["options"]} == {
            "mapped_by_official_cra_t4a_box015_code_list"
        }
        assert all("sha256=" in option["extraction_method"] for option in box015["options"])
        source_fields = [
            field for field in contract["semantic_fields"] if field["value_type"] != "enum"
        ]
        assert len(source_fields) == 39
        source_values = {}
        for index, field in enumerate(source_fields):
            assert field["description"]
            assert field["widgets"]
            assert all(
                widget["x1"] > widget["x0"] and widget["y1"] > widget["y0"]
                for widget in field["widgets"]
            )
            if field["value_type"] == "decimal":
                value = f"{index + 100}.50"
            elif field["value_type"] == "identifier":
                if ":other_information_code_slot:" in field["field_id"]:
                    value = "034" if field["printed_identifier"] == "1" else "123"
                elif field["printed_identifier"] == "012":
                    value = "012345678"
                else:
                    value = "123456789RC0001"
            elif field["value_type"] == "text":
                value = {
                    "recipient_first_name": "Alex",
                    "recipient_initial": "Q",
                    "recipient_last_name": "Example",
                    "recipient_address": "10 Main Street",
                    "payer_name": "Example Payer",
                }.get(field["printed_identifier"], "123456789RC0001")
            elif field["value_type"] == "year":
                value = "2025"
            else:
                raise AssertionError(f"unexpected T4A input type {field['value_type']!r}")
            source_values[field["field_id"]] = value
        source_values[box015["field_id"]] = "3"
        code_id = f"T4A:{t4a_manifest['edition']}:other_information_code_slot:1:0:identifier"
        amount_id = f"T4A:{t4a_manifest['edition']}:other_information_amount_slot:1:0:decimal"
        assert source_values[code_id] == "034"
        source_values[amount_id] = "4321.09"
        invalid_slip = tmp_path / f"invalid-t4a-{language}.pdf"
        with pytest.raises(ValueError, match="at most 3 digits"):
            fill_form(
                t4a_pdf, {code_id: "1034", amount_id: "4321.09"}, invalid_slip, database,
                "T4A", t4a_manifest["edition"], language,
            )
        assert not invalid_slip.exists()
        t4a_filled = tmp_path / f"source-t4a-{language}.pdf"
        slip_fill = fill_form(
            t4a_pdf, source_values, t4a_filled, database,
            "T4A", t4a_manifest["edition"], language,
        )
        assert slip_fill["readback"] == source_values

        t1_field_id = f"5006-R:{t1_manifest['edition']}:line:20600:0:decimal"
        t1_output = tmp_path / f"package-t1-t4a-{language}.pdf"
        report = fill_package(database, {
            "form_id": "5006-R",
            "edition_id": t1_manifest["edition"],
            "language": language,
            "template": str(t1_pdf),
            "output": str(t1_output),
            "supporting_documents": [{
                "document_id": "pension-adjustment-slip",
                "form_id": "T4A",
                "edition_id": t4a_manifest["edition"],
                "language": language,
                "template": str(t4a_filled),
                "field_ids": list(source_values),
            }],
            "transfers": [{
                "source_document_id": "pension-adjustment-slip",
                "source_field_id": amount_id,
                "source_identifier_field_id": code_id,
                "source_identifier_value": "034",
                "target_field_id": t1_field_id,
            }],
        })
        assert report["source_documents"][0]["readback"] == source_values
        assert report["transfers"][0]["source_identifier_value"] == "034"
        assert report["generated_documents"][0]["readback"] == {t1_field_id: "4321.09"}
        assert read_form(
            t1_output, database, "5006-R", t1_manifest["edition"], language, [t1_field_id]
        )["fields"][0]["value"] == "4321.09"

        mismatch_output = tmp_path / f"mismatch-t4a-transfer-{language}.pdf"
        with pytest.raises(ValueError, match="does not match the requested CRA box identifier"):
            fill_package(database, {
                "form_id": "5006-R",
                "edition_id": t1_manifest["edition"],
                "language": language,
                "template": str(t1_pdf),
                "output": str(mismatch_output),
                "supporting_documents": [{
                    "document_id": "pension-adjustment-slip",
                    "form_id": "T4A",
                    "edition_id": t4a_manifest["edition"],
                    "language": language,
                    "template": str(t4a_filled),
                    "field_ids": list(source_values),
                }],
                "transfers": [{
                    "source_document_id": "pension-adjustment-slip",
                    "source_field_id": amount_id,
                    "source_identifier_field_id": code_id,
                    "source_identifier_value": "035",
                    "target_field_id": t1_field_id,
                }],
            })
        assert not mismatch_output.exists()


def test_package_fill_resolves_t4_box42_inside_a_repeating_code_amount_row(tmp_path):
    database = tmp_path / "catalog.sqlite"
    for language, suffix in (("en", "e"), ("fr", "f")):
        t1_pdf, t1_manifest = _ingest(database, f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf")
        t4_pdf, t4_manifest = _ingest(database, f"data/sources/t4/t4-fill-25{suffix}.pdf")
        code_id = f"T4:{t4_manifest['edition']}:other_information_code_slot:1:0:identifier"
        amount_id = f"T4:{t4_manifest['edition']}:other_information_amount_slot:1:0:decimal"
        t4_filled = tmp_path / f"source-t4-box42-{language}.pdf"
        slip_fill = fill_form(
            t4_pdf, {code_id: "42", amount_id: "123.45"}, t4_filled, database,
            "T4", t4_manifest["edition"], language,
        )
        assert slip_fill["readback"] == {amount_id: "123.45", code_id: "42"}

        t1_field_id = f"5006-R:{t1_manifest['edition']}:line:10120:0:decimal"
        t1_output = tmp_path / f"package-t1-t4-box42-{language}.pdf"
        report = fill_package(database, {
            "form_id": "5006-R",
            "edition_id": t1_manifest["edition"],
            "language": language,
            "template": str(t1_pdf),
            "output": str(t1_output),
            "supporting_documents": [{
                "document_id": "commission-slip",
                "form_id": "T4",
                "edition_id": t4_manifest["edition"],
                "language": language,
                "template": str(t4_filled),
                "field_ids": [code_id, amount_id],
            }],
            "transfers": [{
                "source_document_id": "commission-slip",
                "source_field_id": amount_id,
                "source_identifier_field_id": code_id,
                "source_identifier_value": "42",
                "target_field_id": t1_field_id,
            }],
        })
        assert report["source_documents"][0]["readback"] == {amount_id: "123.45", code_id: "42"}
        assert report["transfers"][0]["source_identifier_value"] == "42"
        assert report["generated_documents"][0]["readback"] == {t1_field_id: "123.45"}
        assert read_form(
            t1_output, database, "5006-R", t1_manifest["edition"], language, [t1_field_id]
        )["fields"][0]["value"] == "123.45"


def test_fixed_t4_box52_slip1_is_fillable_and_protected_slip2_copies_stay_unbound(tmp_path):
    database = tmp_path / "catalog.sqlite"
    for language, suffix in (("en", "e"), ("fr", "f")):
        t1_pdf, t1_manifest = _ingest(database, f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf")
        t4_pdf, t4_manifest = _ingest(database, f"data/sources/t4/t4-fill-25{suffix}.pdf")
        source_id = f"T4:{t4_manifest['edition']}:box:52:0:decimal"
        if language == "fr":
            with sqlite3.connect(database) as db:
                raw_mismatch = db.execute(
                    "SELECT 1 FROM xfa_fields WHERE sha256=? AND template_path LIKE '%Slip2.Box20.Slip1Box20' "
                    "AND printed_identifier='52' AND dataset_path_candidate='form1.Slip1Box20'",
                    (t4_manifest["sha256"],),
                ).fetchone()
            assert raw_mismatch is not None
            with sqlite3.connect(database) as db:
                mismatched_copy_bindings = db.execute(
                    "SELECT template_path FROM field_bindings WHERE sha256=? "
                    "AND template_path IN ('form1.Page1.Slip2.Box20.Slip1Box20', "
                    "'form1.Page1.Slip2.Box52.Slip1Box52')",
                    (t4_manifest["sha256"],),
                ).fetchall()
            assert mismatched_copy_bindings == []
            source_output = tmp_path / f"source-t4-box52-{language}.pdf"
            source_fill = fill_form(
                t4_pdf, {source_id: "765.43"}, source_output, database,
                "T4", t4_manifest["edition"], language,
            )
            assert source_fill["readback"] == {source_id: "765.43"}
            assert read_form(
                source_output, database, "T4", t4_manifest["edition"], language, [source_id]
            )["fields"][0]["value"] == "765.43"
            continue
        source_output = tmp_path / f"source-t4-box52-{language}.pdf"
        source_fill = fill_form(
            t4_pdf, {source_id: "765.43"}, source_output, database,
            "T4", t4_manifest["edition"], language,
        )
        assert source_fill["readback"] == {source_id: "765.43"}
        target_id = f"5006-R:{t1_manifest['edition']}:line:20600:0:decimal"
        target_output = tmp_path / f"package-t1-t4-box52-{language}.pdf"
        report = fill_package(database, {
            "form_id": "5006-R",
            "edition_id": t1_manifest["edition"],
            "language": language,
            "template": str(t1_pdf),
            "output": str(target_output),
            "supporting_documents": [{
                "document_id": "pension-adjustment-slip",
                "form_id": "T4",
                "edition_id": t4_manifest["edition"],
                "language": language,
                "template": str(source_output),
                "field_ids": [source_id],
            }],
            "transfers": [{
                "source_document_id": "pension-adjustment-slip",
                "source_field_id": source_id,
                "target_field_id": target_id,
            }],
        })
        assert report["transfers"][0]["status"] == "copied"
        assert report["generated_documents"][0]["readback"] == {target_id: "765.43"}
