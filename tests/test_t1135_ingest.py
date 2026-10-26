"""The T1-referenced T1135 artifact is catalogued with honest XFA limits."""

import json
import hashlib
import sqlite3
import subprocess
import sys
from pathlib import Path

from pypdf import PdfReader
import pytest

from cra_forms.batch import ingest_tree
from cra_forms.catalog import describe_form
from cra_forms.geometry_ingest import ingest_pdfjs_xfa_geometry
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form
from cra_forms.xfa_runtime import fill_xfa_values


ROOT = Path(__file__).parents[1]
T1_EDITION = "5006-R-2025-Ontario"
T1135_EDITION = "T1135-2023-fillable"
T1_FIXTURES = {
    "en": ROOT / "data/sources/t1-ontario/5006-r-fill-25e.pdf",
    "fr": ROOT / "data/sources/t1-ontario/5006-r-fill-25f.pdf",
}
T1135_FIXTURES = {
    "en": ROOT / "data/sources/t1135/t1135-fill-23e.pdf",
    "fr": ROOT / "data/sources/t1135/t1135-fill-23f.pdf",
}
T1135_UNBOUND_ROW1_CELLS = {
    "Table1": {"Cell3", "Cell3A", "Cell4"},
    "Table2B": {"Cell3", "Cell3A", "Cell4"},
    "Table3B": {"Cell3", "Cell3A", "Cell6"},
    "Table4": {"Cell3", "Cell3A", "Cell4"},
    "Table5": {"Cell3", "Cell3A", "Cell4"},
    "Table6": {"Cell3", "Cell3A", "Cell4"},
    "Table7": {"Cell3", "Cell3A", "Cell4"},
}
T1135_UNBOUND_TOTAL_CELLS = {
    "Table1": {"Cell3", "Cell4"},
    "Table2B": {"Cell3", "Cell4", "Cell5"},
    "Table3B": {"Cell3", "Cell5", "Cell6"},
    "Table4": {"Cell3", "Cell4", "Cell5", "Cell6"},
    "Table5": {"Cell3", "Cell4", "Cell5"},
    "Table6": {"Cell3", "Cell4", "Cell5"},
    "Table7": {"Cell3", "Cell4", "Cell5"},
}


def _ingest_fixture(pdf: Path, database: Path) -> None:
    manifest = json.loads(
        pdf.with_suffix(".manifest.json").read_text(encoding="utf-8")
    )
    ingest_pdf(pdf, manifest, database)


def test_t1135_catalogs_bilingually_and_resolves_the_t1_document_target(tmp_path):
    database = tmp_path / "t1135.sqlite"
    # Ingest the T1 reference first to prove a later form registration resolves
    # an existing candidate instead of depending on tree sort order.
    for language in ("en", "fr"):
        _ingest_fixture(T1_FIXTURES[language], database)
    for language in ("en", "fr"):
        _ingest_fixture(T1135_FIXTURES[language], database)

    with sqlite3.connect(database) as db:
        targets = db.execute(
            "SELECT DISTINCT rt.target_form_id, rt.target_form_id_candidate, "
            "rt.resolution_status FROM rule_targets rt JOIN rules r USING(rule_id) "
            "WHERE r.form_id='5006-R' AND rt.target_form_id_candidate='T1135'"
        ).fetchall()
    assert targets == [("T1135", "T1135", "catalogued")]

    expected_titles = {
        "en": "T1135 Foreign Income Verification Statement",
        "fr": "T1135 Bilan de vérification du revenu étranger",
    }
    expected_purpose_markers = {
        "en": "Form T1135 has a two-tier information reporting structure",
        "fr": "Le formulaire T1135 présente une structure de déclaration de renseignements à deux paliers",
    }
    for language, pdf in T1135_FIXTURES.items():
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        contract = describe_form(database, "T1135", language, T1135_EDITION)
        assert contract["form"] == {
            "family": "T1",
            "form_id": "T1135",
            "role": "supporting_input",
        }
        assert contract["localization"]["title"] == expected_titles[language]
        assert contract["localization"]["purpose"] == manifest["purpose"]
        assert contract["localization"]["purpose_status"] == "source_text_candidate"
        purpose_source = next(
            source for source in contract["localization_sources"]
            if source["metadata_key"] == "purpose"
        )
        configured_purpose = next(
            source for source in manifest["localization_sources"]
            if source["metadata_key"] == "purpose"
        )
        assert expected_purpose_markers[language] in purpose_source["source_text"]
        assert purpose_source["source_text"] == manifest["purpose"]
        assert purpose_source["source_url"] == configured_purpose["source_url"]
        assert purpose_source["source_sha256"] == configured_purpose["source_sha256"]
        assert purpose_source["extraction_method"] == "cra-t1135-guide-two-tier-purpose-v1"
        semantic_fields = {field["printed_identifier"]: field for field in contract["semantic_fields"]}
        base_fields = {
            "reporting_entity_city", "reporting_entity_street_number",
            "reporting_entity_street", "reporting_entity_province_or_territory",
            "reporting_entity_postal_code", "reporting_entity_country_code",
            "functional_currency_code",
            "taxation_period_from", "taxation_period_to",
        }
        part_a_country_fields = {
            "part_a_country_code_1", "part_a_country_code_2", "part_a_country_code_3",
        }
        certification_fields = {
            "certification_date", "certification_phone", "certification_position",
            "certification_name", "certification_other_address", "certification_other_phone",
            "certification_other_postal_code", "certification_other_name",
        }
        protected_entity_fields = {
            "entity_corporation_name", "entity_individual_sin",
            "entity_individual_first_name", "entity_individual_initial",
            "entity_individual_last_name", "entity_partnership_name", "entity_trust_name",
            "entity_business_number_first_9", "entity_business_number_last_4",
            "entity_partnership_account_first_9", "entity_partnership_account_last_4",
            "entity_trust_account_first_2", "entity_trust_account_middle_4",
            "entity_trust_account_last_2",
        }
        assert base_fields | part_a_country_fields <= set(semantic_fields)
        assert certification_fields <= set(semantic_fields)
        assert protected_entity_fields <= set(semantic_fields)
        assert all(
            semantic_fields[key]["binding_status"] == "candidate_read_only_static"
            and semantic_fields[key]["value_type"] == "text"
            for key in protected_entity_fields
        )
        assert all(
            semantic_fields[key]["binding_status"] == "candidate_pure_xfa"
            and semantic_fields[key]["source_template_path"]
            and semantic_fields[key]["description"]
            for key in certification_fields
        )
        assert semantic_fields["certification_date"]["value_type"] == "date"
        assert semantic_fields["certification_date"]["filling_instructions"]
        assert semantic_fields["certification_phone"]["filling_instructions"]
        property_fields = {
            key for key in semantic_fields if key.startswith("property_type_")
        }
        assert len(property_fields) == 7
        row_fields = (set(semantic_fields) - base_fields - property_fields
                      - {"amended_return"}
                      - {"reporting_entity_type", "reporting_method", "foreign_property_cost_band",
                         "part_a_gain_from_disposition",
                         "part_a_gross_income_from_specified_foreign_property"}
                      - part_a_country_fields - certification_fields - protected_entity_fields)
        unbound_row_fields = {
            key for key in row_fields
            if semantic_fields[key]["binding_status"] == "candidate_unbound_xfa"
        }
        assert len(row_fields) == 63
        assert len(unbound_row_fields) == 42
        assert all(key.startswith("table") for key in row_fields)
        assert sum(semantic_fields[key]["value_type"] == "enum" for key in row_fields) == 7
        assert semantic_fields["reporting_entity_street_number"]["value_type"] == "decimal"
        assert semantic_fields["reporting_entity_street"]["value_type"] == "text"
        assert semantic_fields["reporting_entity_province_or_territory"]["value_type"] == "text"
        assert semantic_fields["reporting_entity_postal_code"]["value_type"] == "text"
        assert semantic_fields["reporting_entity_country_code"]["value_type"] == "enum"
        assert semantic_fields["reporting_entity_type"]["value_type"] == "enum"
        assert semantic_fields["reporting_method"]["value_type"] == "enum"
        assert semantic_fields["foreign_property_cost_band"]["value_type"] == "enum"
        assert [option["option_value"] for option in semantic_fields["reporting_entity_type"]["options"]] == [
            "1", "2", "3", "4",
        ]
        assert [option["option_value"] for option in semantic_fields["reporting_method"]["options"]] == [
            "1", "2",
        ]
        assert [option["option_value"] for option in semantic_fields["foreign_property_cost_band"]["options"]] == [
            "1", "2",
        ]
        assert semantic_fields["reporting_entity_country_code"]["options"]
        assert all(option["mapping_status"] == "saved_value_without_label"
                   for option in semantic_fields["reporting_entity_country_code"]["options"])
        assert semantic_fields["functional_currency_code"]["value_type"] == "enum"
        assert semantic_fields["functional_currency_code"]["options"]
        assert all(option["mapping_status"] == "saved_value_without_label"
                   for option in semantic_fields["functional_currency_code"]["options"])
        assert semantic_fields["taxation_period_from"]["value_type"] == "date"
        assert len(semantic_fields) == 110
        artifact = contract["artifacts"][0]
        assert artifact["read_status"] == "supported"
        assert artifact["fill_status"] == "supported"
        assert manifest["capability_scope"]["scope_id"] == "T1135-2023-mapped-tax-fields-v1"
        assert artifact["counts"]["xfa_fields"] == 150
        assert artifact["counts"]["widgets"] == 0
        assert artifact["coverage"]["counts"]["unresolved_xfa_fields"] == 76
        no_bind_candidates = [
            field for field in artifact["coverage"]["unresolved_xfa_fields"]
            if field["status"] == "explicit_no_bind_semantic_candidate"
        ]
        assert len(no_bind_candidates) == 44
        assert artifact["coverage"]["counts"]["unclassified_xfa_fields"] == 0
        validation_actions = [
            field for field in artifact["coverage"]["unresolved_xfa_fields"]
            if field["field_name"].startswith("ValidatePrint")
        ]
        assert len(validation_actions) == 3
        assert all(field["status"] == "validation_print_action_not_tax_data"
                   for field in validation_actions)
        row_actions = [
            field for field in artifact["coverage"]["unresolved_xfa_fields"]
            if field["field_name"] in {"AddRowA", "RemoveRowA"}
        ]
        assert len(row_actions) == 14
        assert all(field["status"] == "dynamic_table_row_action_not_tax_data"
                   for field in row_actions)
        total_candidates = [
            field for field in no_bind_candidates
            if ".Total." in field["template_path"]
        ]
        assert len(total_candidates) == 21
        conditional_codes = [
            field for field in artifact["coverage"]["unresolved_xfa_fields"]
            if field["status"] == "conditional_entity_code_access_unresolved"
        ]
        assert len(conditional_codes) == 7
        format_markers = [
            field for field in artifact["coverage"]["unresolved_xfa_fields"]
            if field["status"] == "protected_account_number_format_marker_not_tax_data"
        ]
        assert len(format_markers) == 5


def test_t1135_unbound_row1_amounts_are_normalized_without_claiming_write_support(tmp_path):
    database = tmp_path / "t1135-unbound-row1.sqlite"
    for language, pdf in T1135_FIXTURES.items():
        _ingest_fixture(pdf, database)

    with sqlite3.connect(database) as db:
        before = (
            db.execute("SELECT count(*) FROM semantic_fields WHERE form_id='T1135'").fetchone()[0],
            db.execute("SELECT count(*) FROM field_bindings b JOIN semantic_fields s USING(field_id) "
                       "WHERE s.form_id='T1135'").fetchone()[0],
        )
    for language, pdf in T1135_FIXTURES.items():
        _ingest_fixture(pdf, database)
    with sqlite3.connect(database) as db:
        after = (
            db.execute("SELECT count(*) FROM semantic_fields WHERE form_id='T1135'").fetchone()[0],
            db.execute("SELECT count(*) FROM field_bindings b JOIN semantic_fields s USING(field_id) "
                       "WHERE s.form_id='T1135'").fetchone()[0],
        )
    assert after == before

    contracts = {
        language: describe_form(database, "T1135", language, T1135_EDITION)
        for language in ("en", "fr")
    }
    expected_keys = {
        f"{table.lower()}_row1_{cell.lower()}"
        for table, cells in T1135_UNBOUND_ROW1_CELLS.items()
        for cell in cells
    }
    assert len(expected_keys) == 21
    ids_by_language = {}
    for language, contract in contracts.items():
        fields = {
            field["printed_identifier"]: field
            for field in contract["semantic_fields"]
            if field["printed_identifier"] in expected_keys
        }
        assert set(fields) == expected_keys
        ids_by_language[language] = {field["field_id"] for field in fields.values()}
        for semantic_key, field in fields.items():
            assert field["value_type"] == "decimal"
            assert field["binding_status"] == "candidate_unbound_xfa"
            assert field["dataset_path_candidate"] is None
            assert field["source_template_path"]
            assert field["description"].endswith("Row 1." if language == "en" else "Rangée 1.")
            source_cell = next(
                cell for table, cells in T1135_UNBOUND_ROW1_CELLS.items()
                for cell in cells
                if semantic_key == f"{table.lower()}_row1_{cell.lower()}"
            )
            assert field["source_template_path"].endswith(f".{source_cell}")
    assert ids_by_language["en"] == ids_by_language["fr"]

    field = next(
        item for item in contracts["en"]["semantic_fields"]
        if item["printed_identifier"] == "table1_row1_cell3"
    )
    blank = read_form(
        T1135_FIXTURES["en"], database, "T1135", T1135_EDITION, "en", [field["field_id"]]
    )
    assert blank["fields"][0]["value_status"] == "explicit_no_bind"
    assert blank["fields"][0]["value"] is None
    output = tmp_path / "unsupported-unbound-row1.pdf"
    with pytest.raises(ValueError, match="no verified writable field path"):
        fill_form(
            T1135_FIXTURES["en"], {field["field_id"]: "123.45"}, output,
            database, "T1135", T1135_EDITION, "en",
        )
    assert not output.exists()


def test_t1135_part_a_unbound_totals_are_explicit_nonwritable_candidates(tmp_path):
    expected = {
        "part_a_gain_from_disposition": {
            "en": "Gain(loss) from the disposition from all specified foreign property",
            "fr": "Gain/perte provenant de la disposition de tous les biens étrangers déterminés",
            "path": "form1.Page1.PartA.Gain",
        },
        "part_a_gross_income_from_specified_foreign_property": {
            "en": "Gross income from all specified foreign property",
            "fr": "Revenu brut provenant de tous les biens étrangers déterminés",
            "path": "form1.Page1.PartA.IncomeSpecified",
        },
    }
    field_ids = None
    for language, template in T1135_FIXTURES.items():
        database = tmp_path / f"t1135-unbound-part-a-{language}.sqlite"
        _ingest_fixture(template, database)
        contract = describe_form(database, "T1135", language, T1135_EDITION)
        fields = {f["printed_identifier"]: f for f in contract["semantic_fields"]}
        assert set(expected) <= fields.keys()
        assert len(fields) == 110
        current_ids = {key: fields[key]["field_id"] for key in expected}
        if field_ids is None:
            field_ids = current_ids
        else:
            assert current_ids == field_ids
        for key, details in expected.items():
            field = fields[key]
            assert field["value_type"] == "decimal"
            assert field["description"] == details[language]
            assert field["source_template_path"] == details["path"]
            assert field["dataset_match_status"] == "explicit_no_bind"
            assert field["dataset_path_candidate"] is None
            assert field["binding_status"] == "candidate_unbound_xfa"
            result = read_form(
                template, database, "T1135", T1135_EDITION, language, [field["field_id"]],
            )
            assert result["fields"][0]["value_status"] == "explicit_no_bind"
            assert result["fields"][0]["value"] is None
            output = tmp_path / f"{key}-{language}.pdf"
            with pytest.raises(ValueError, match="no verified writable field path"):
                fill_form(
                    template, {field["field_id"]: "123.45"}, output,
                    database, "T1135", T1135_EDITION, language,
                )
            assert not output.exists()


def test_t1135_readonly_table_totals_are_explicit_unbound_outputs(tmp_path):
    ids_by_language = {}
    for language, template in T1135_FIXTURES.items():
        database = tmp_path / f"t1135-table-totals-{language}.sqlite"
        _ingest_fixture(template, database)
        contract = describe_form(database, "T1135", language, T1135_EDITION)
        fields = {field["printed_identifier"]: field for field in contract["semantic_fields"]}
        expected = {
            f"{table.lower()}_total_{cell.lower()}"
            for table, cells in T1135_UNBOUND_TOTAL_CELLS.items()
            for cell in cells
        }
        totals = {key: fields[key] for key in expected}
        assert len(totals) == 21
        ids_by_language[language] = {field["field_id"] for field in totals.values()}
        for key, field in totals.items():
            assert field["value_type"] == "decimal"
            assert field["access"] == "readOnly"
            assert field["binding_status"] == "candidate_unbound_xfa"
            assert field["dataset_match_status"] == "explicit_no_bind"
            assert field["dataset_path_candidate"] is None
            assert field["source_template_path"].endswith(
                f".Total.{key.rsplit('_', 1)[-1].capitalize()}"
            )
            assert field["description"].endswith("Total.")
            result = read_form(
                template, database, "T1135", T1135_EDITION, language,
                [field["field_id"]],
            )
            assert result["fields"][0]["value_status"] == "explicit_no_bind"
            output = tmp_path / f"{key}-{language}.pdf"
            with pytest.raises(ValueError, match="read-only"):
                fill_form(
                    template, {field["field_id"]: "123.45"}, output,
                    database, "T1135", T1135_EDITION, language,
                )
            assert not output.exists()
    assert ids_by_language["en"] == ids_by_language["fr"]


def test_t1135_protected_entity_identity_fields_are_read_only_outputs(tmp_path):
    expected_labels = {
        "en": {
            "entity_corporation_name": "Corporation's name.",
            "entity_individual_sin": "Individual's social insurance number. 9 digits.",
            "entity_individual_first_name": "Individual's first name.",
            "entity_individual_initial": "Individual's initial.",
            "entity_individual_last_name": "Individual's last name.",
            "entity_partnership_name": "Partnership's name.",
            "entity_trust_name": "Trust's name.",
            "entity_business_number_first_9": "First 9 digits of the business number.",
            "entity_business_number_last_4": "Last 4 digits of the business number.",
            "entity_partnership_account_first_9": "First 9 digits of the partnership's account number.",
            "entity_partnership_account_last_4": "Last 4 digits of the partnership's account number.",
            "entity_trust_account_first_2": "First 2 digits of the Trust Account Number.",
            "entity_trust_account_middle_4": "Second 4 digits of the Trust Account Number.",
            "entity_trust_account_last_2": "Third 2 digits of the Trust Account Number.",
        },
        "fr": {
            "entity_corporation_name": "Nom de la société.",
            "entity_individual_sin": "Numéro d'assurance sociale du particulier. 9 chiffres.",
            "entity_individual_first_name": "Prénom du particulier.",
            "entity_individual_initial": "Initiale du particulier.",
            "entity_individual_last_name": "Nom du particulier.",
            "entity_partnership_name": "Nom de la société de personnes.",
            "entity_trust_name": "Nom de la fiducie.",
            "entity_business_number_first_9": "9 premiers chiffres du numéro d'entreprise.",
            "entity_business_number_last_4": "4 derniers chiffres du numéro d'entreprise.",
            "entity_partnership_account_first_9": "9 premiers chiffres du numéro de compte de la société de personnes.",
            "entity_partnership_account_last_4": "4 derniers chiffres du numéro de compte de la société de personnes.",
            "entity_trust_account_first_2": "2 premiers chiffres du numéro de compte.",
            "entity_trust_account_middle_4": "4 deuxième chiffres du numéro de compte.",
            "entity_trust_account_last_2": "2 troisième chiffres du numéro de compte.",
        },
    }
    for language, template in T1135_FIXTURES.items():
        database = tmp_path / f"t1135-protected-outputs-{language}.sqlite"
        _ingest_fixture(template, database)
        fields = {
            field["printed_identifier"]: field
            for field in describe_form(database, "T1135", language, T1135_EDITION)["semantic_fields"]
            if field["printed_identifier"] in expected_labels[language]
        }
        assert set(fields) == set(expected_labels[language])
        for semantic_key, label in expected_labels[language].items():
            field = fields[semantic_key]
            assert field["description"] == label
            assert field["access"] == "protected"
            assert field["binding_status"] == "candidate_read_only_static"
            assert field["source_template_path"] == field["dataset_path_candidate"]

        values = {
            key: ("123456789" if key == "entity_individual_sin" else f"Test {key}")
            for key in fields
        }
        populated = tmp_path / f"t1135-protected-outputs-filled-{language}.pdf"
        fill_xfa_values(
            template, populated,
            {fields[key]["dataset_path_candidate"]: value for key, value in values.items()},
        )
        readback = read_form(
            populated, database, "T1135", T1135_EDITION, language,
            [field["field_id"] for field in fields.values()],
        )
        assert {field["printed_identifier"]: field["value"] for field in readback["fields"]} == values

        output = tmp_path / f"t1135-protected-output-write-rejected-{language}.pdf"
        first = next(iter(fields.values()))
        with pytest.raises(ValueError, match="is read-only"):
            fill_form(
                template, {first["field_id"]: "must not replace protected identity"}, output,
                database, "T1135", T1135_EDITION, language,
            )
        assert not output.exists()


def test_t1135_pure_xfa_dataset_fields_roundtrip_bilingually(tmp_path):
    for language, template in T1135_FIXTURES.items():
        database = tmp_path / f"t1135-{language}.sqlite"
        manifest_path = template.with_suffix(".manifest.json")

        def cli(*args):
            return subprocess.run(
                [sys.executable, "-m", "cra_forms", *map(str, args)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )

        ingested = cli("ingest", "--manifest", manifest_path, "--pdf", template, "--database", database)
        assert ingested.returncode == 0, ingested.stderr
        described = cli(
            "describe", "--form", "T1135", "--edition", T1135_EDITION,
            "--language", language, "--database", database,
        )
        assert described.returncode == 0, described.stderr
        contract = json.loads(described.stdout)
        fields = {field["printed_identifier"]: field["field_id"] for field in contract["semantic_fields"]}
        values = {
            fields["reporting_entity_city"]: "Ottawa",
            fields["reporting_entity_street_number"]: "123",
            fields["reporting_entity_street"]: "Main Street",
            fields["reporting_entity_province_or_territory"]: "ON",
            fields["reporting_entity_postal_code"]: "K1A 0B1",
            fields["taxation_period_from"]: "2025-01-01",
            fields["taxation_period_to"]: "2025-12-31",
            fields["certification_date"]: "2025-12-31",
            fields["certification_phone"]: "6135550123",
            fields["certification_position"]: "Director",
            fields["certification_name"]: "Example Contact",
            fields["certification_other_address"]: "123 Main Street",
            fields["certification_other_phone"]: "4165550123",
            fields["certification_other_postal_code"]: "K1A0B1",
            fields["certification_other_name"]: "Other Contact",
        }
        selected_fields = [part for field_id in values for part in ("--field", field_id)]
        blank_command = cli("read", "--pdf", template, "--database", database, *selected_fields)
        assert blank_command.returncode == 0, blank_command.stderr
        blank = json.loads(blank_command.stdout)
        assert {field["field_id"]: field["value_status"] for field in blank["fields"]} == {
            field_id: "blank" for field_id in values
        }

        values_path = tmp_path / f"values-{language}.json"
        values_path.write_text(json.dumps(values), encoding="utf-8")
        output = tmp_path / f"t1135-filled-{language}.pdf"
        fill_command = cli(
            "fill", "--template", template, "--values", values_path, "--output", output,
            "--form", "T1135", "--edition", T1135_EDITION, "--language", language,
            "--database", database,
        )
        assert fill_command.returncode == 0, fill_command.stderr
        result = json.loads(fill_command.stdout)
        assert result["status"] == "written_with_readback"
        assert result["readback"] == values
        filled_root = PdfReader(output).trailer["/Root"].get_object()
        assert bool(filled_root["/NeedsRendering"])
        assert str(filled_root["/Lang"]) == language
        populated_command = cli("read", "--pdf", output, "--database", database, *selected_fields)
        assert populated_command.returncode == 0, populated_command.stderr
        populated = json.loads(populated_command.stdout)
        assert {field["field_id"]: field["value"] for field in populated["fields"]} == values
        start_field = next(field for field in populated["fields"] if field["field_id"] == fields["taxation_period_from"])
        assert start_field["raw_value"] == "20250101"


def test_t1135_reporting_exclusive_groups_roundtrip_bilingually(tmp_path):
    expected_labels = {
        "en": ["Individual", "Corporation", "Trust", "Partnership"],
        "fr": ["Particulier", "Société", "Fiducie", "Société de personnes"],
    }
    expected_method_labels = {
        "en": ["Part A – Simplified reporting method", "or Part B – Detailed reporting method"],
        "fr": ["Partie A – Méthode de déclaration simplifiée", "Partie B – Méthode de déclaration détaillée"],
    }
    expected_cost_band_labels = {
        "en": [
            "If the total cost of all specified foreign property held at any time during the year exceeds $100,000 but was less than $250,000, you are required to complete either Part A or Part B;",
            "If the total cost of all specified foreign property held at any time during the year was $250,000 or more, you are required to complete Part B.",
        ],
        "fr": [
            "Si le coût total de tous les biens étrangers déterminés détenus à un moment donné durant l'année s'est élevé à plus de 100 000 $, mais à moins de 250 000 $, vous êtes tenu de remplir la partie A ou la partie B;",
            "Si le coût total de tous les biens étrangers déterminés détenus à un moment donné durant l'année s'est élevé à 250 000 $ ou plus, vous êtes tenu de remplir la partie B.",
        ],
    }
    for language, template in T1135_FIXTURES.items():
        database = tmp_path / f"t1135-entity-type-{language}.sqlite"
        _ingest_fixture(template, database)
        contract = describe_form(database, "T1135", language, T1135_EDITION)
        field = next(
            field for field in contract["semantic_fields"]
            if field["printed_identifier"] == "reporting_entity_type"
        )
        method = next(
            item for item in contract["semantic_fields"]
            if item["printed_identifier"] == "reporting_method"
        )
        cost_band = next(
            item for item in contract["semantic_fields"]
            if item["printed_identifier"] == "foreign_property_cost_band"
        )
        assert field["value_type"] == "enum"
        assert field["source_template_path"].endswith(".RadioButtonList")
        with sqlite3.connect(database) as db:
            options = db.execute(
                "SELECT option_value, option_label, mapping_status FROM field_options "
                "WHERE field_id=? AND sha256=? ORDER BY option_index",
                (field["field_id"], json.loads(template.with_suffix(".manifest.json").read_text())["sha256"]),
            ).fetchall()
        assert [row[0] for row in options] == ["1", "2", "3", "4"]
        assert [row[1] for row in options] == expected_labels[language]
        assert {row[2] for row in options} == {"mapped_by_xfa_saved_item_order"}
        with sqlite3.connect(database) as db:
            method_options = db.execute(
                "SELECT option_value, option_label, mapping_status FROM field_options "
                "WHERE field_id=? AND sha256=? ORDER BY option_index",
                (method["field_id"], json.loads(template.with_suffix(".manifest.json").read_text())["sha256"]),
            ).fetchall()
        assert [row[:2] for row in method_options] == [
            ("1", expected_method_labels[language][0]),
            ("2", expected_method_labels[language][1]),
        ]
        assert {row[2] for row in method_options} == {"mapped_by_xfa_saved_item_order"}
        with sqlite3.connect(database) as db:
            cost_options = db.execute(
                "SELECT option_value, option_label, mapping_status FROM field_options "
                "WHERE field_id=? AND sha256=? ORDER BY option_index",
                (cost_band["field_id"], json.loads(template.with_suffix(".manifest.json").read_text())["sha256"]),
            ).fetchall()
        assert [row[:2] for row in cost_options] == [
            ("1", expected_cost_band_labels[language][0]),
            ("2", expected_cost_band_labels[language][1]),
        ]
        assert {row[2] for row in cost_options} == {"mapped_by_xfa_saved_item_order"}
        with sqlite3.connect(database) as db:
            assert db.execute(
                "SELECT count(*) FROM xfa_fields WHERE sha256=? AND control_type='exclusiveGroup'",
                (json.loads(template.with_suffix(".manifest.json").read_text())["sha256"],),
            ).fetchone()[0] == 5

        for option_value in ("1", "2", "3", "4"):
            output = tmp_path / f"t1135-entity-type-{language}-{option_value}.pdf"
            result = fill_form(
                template, {field["field_id"]: option_value}, output, database,
                "T1135", T1135_EDITION, language,
            )
            assert result["readback"] == {field["field_id"]: option_value}
            readback = read_form(
                output, database, "T1135", T1135_EDITION, language, [field["field_id"]],
            )
            assert readback["fields"][0]["value"] == option_value


        for option_value in ("1", "2"):
            output = tmp_path / f"t1135-reporting-method-{language}-{option_value}.pdf"
            result = fill_form(
                template, {method["field_id"]: option_value}, output, database,
                "T1135", T1135_EDITION, language,
            )
            assert result["readback"] == {method["field_id"]: option_value}
            readback = read_form(
                output, database, "T1135", T1135_EDITION, language, [method["field_id"]],
            )
            assert readback["fields"][0]["value"] == option_value
        for option_value in ("1", "2"):
            output = tmp_path / f"t1135-cost-band-{language}-{option_value}.pdf"
            result = fill_form(
                template, {cost_band["field_id"]: option_value}, output, database,
                "T1135", T1135_EDITION, language,
            )
            assert result["readback"] == {cost_band["field_id"]: option_value}
            readback = read_form(
                output, database, "T1135", T1135_EDITION, language, [cost_band["field_id"]],
            )
            assert readback["fields"][0]["value"] == option_value

def test_t1135_conditional_code_groups_stay_raw_until_access_is_resolved(tmp_path):
    """Do not expose entity-dependent, protected code groups as writable enums."""
    groups = {
        "form1.Page1.Pos1_Sub.Section1_Sub.Section1_IndividualCode_Group.IndividualCode_Options":
            "form1.IndividualCode_Options",
        "form1.Page1.Pos1_Sub.Section1_Sub.Section1_PartnershipCode.PartnershipCode_Options":
            "form1.PartnershipCode_Options",
    }
    for language, template in T1135_FIXTURES.items():
        database = tmp_path / f"t1135-conditional-codes-{language}.sqlite"
        _ingest_fixture(template, database)
        contract = describe_form(database, "T1135", language, T1135_EDITION)
        assert not {"individual_code", "partnership_code"} & {
            field["printed_identifier"] for field in contract["semantic_fields"]
        }
        manifest = json.loads(template.with_suffix(".manifest.json").read_text())
        with sqlite3.connect(database) as db:
            rows = db.execute(
                "SELECT template_path, dataset_path_candidate, dataset_match_status, access, "
                "control_type, control_states_json FROM xfa_fields WHERE sha256=? AND template_path IN (?, ?)",
                (manifest["sha256"], *groups),
            ).fetchall()
        assert len(rows) == 2
        for path, dataset_path, match, access, control_type, states_json in rows:
            expected_dataset = groups[path]
            assert dataset_path == expected_dataset
            assert match == "unique_name_candidate"
            assert access == ("protected" if language == "en" else None)
            assert control_type == "exclusiveGroup"
            assert [state["value"] for state in json.loads(states_json)] in (["1", "2"], ["1", "2", "3"])


def test_t1135_all_fields_extract_and_supported_slice_roundtrips_unfiltered(tmp_path):
    """Extract 89 candidates; fill only controls with verified write values."""
    from jsonschema import Draft202012Validator

    expected_identifiers = {
        "amended_return", "certification_date", "certification_name",
        "certification_other_address", "certification_other_name",
        "certification_other_phone", "certification_other_postal_code",
        "certification_phone", "certification_position",
        "functional_currency_code", "part_a_country_code_1",
        "part_a_country_code_2", "part_a_country_code_3",
        "property_type_funds", "property_type_indebtedness",
        "property_type_interests", "property_type_other_property",
        "property_type_property_held_in_canadian_account",
        "property_type_real_property", "property_type_shares",
        "reporting_entity_city", "reporting_entity_country_code",
        "part_a_gain_from_disposition", "part_a_gross_income_from_specified_foreign_property",
        "reporting_entity_type", "reporting_method", "foreign_property_cost_band",
        "reporting_entity_postal_code", "reporting_entity_province_or_territory",
        "reporting_entity_street", "reporting_entity_street_number",
        "table1_row1_cell1", "table1_row1_cell2",
        "table2b_row1_cell1", "table2b_row1_cell2", "table2b_row1_cell5",
        "table3b_row1_cell1", "table3b_row1_cell2", "table3b_row1_cell7",
        "table4_row1_cell1", "table4_row1_cell2", "table4_row1_cell5",
        "table4_row1_cell6", "table5_row1_cell1", "table5_row1_cell2",
        "table5_row1_cell5", "table6_row1_cell1", "table6_row1_cell2",
        "table6_row1_cell5", "table7_row1_cell1", "table7_row1_cell2",
        "table7_row1_cell5", "taxation_period_from", "taxation_period_to",
    }
    expected_unbound_identifiers = {
        f"{table.lower()}_row1_{cell.lower()}"
        for table, cells in T1135_UNBOUND_ROW1_CELLS.items()
        for cell in cells
    }
    expected_unbound_identifiers |= {
        f"{table.lower()}_total_{cell.lower()}"
        for table, cells in T1135_UNBOUND_TOTAL_CELLS.items()
        for cell in cells
    }
    expected_unbound_identifiers |= {
        "part_a_gain_from_disposition",
        "part_a_gross_income_from_specified_foreign_property",
    }
    expected_identifiers |= expected_unbound_identifiers
    protected_entity_identifiers = {
        "entity_corporation_name", "entity_individual_sin",
        "entity_individual_first_name", "entity_individual_initial",
        "entity_individual_last_name", "entity_partnership_name", "entity_trust_name",
        "entity_business_number_first_9", "entity_business_number_last_4",
        "entity_partnership_account_first_9", "entity_partnership_account_last_4",
        "entity_trust_account_first_2", "entity_trust_account_middle_4",
        "entity_trust_account_last_2",
    }
    expected_identifiers |= protected_entity_identifiers

    for language, template in T1135_FIXTURES.items():
        database = tmp_path / f"t1135-all-{language}.sqlite"
        manifest_path = template.with_suffix(".manifest.json")

        def cli(*args):
            return subprocess.run(
                [sys.executable, "-m", "cra_forms", *map(str, args)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )

        ingested = cli("ingest", "--manifest", manifest_path, "--pdf", template,
                       "--database", database)
        assert ingested.returncode == 0, ingested.stderr
        described = cli("describe", "--form", "T1135", "--edition", T1135_EDITION,
                        "--language", language, "--database", database)
        assert described.returncode == 0, described.stderr
        contract = json.loads(described.stdout)
        semantic_fields = contract["semantic_fields"]
        assert {field["printed_identifier"] for field in semantic_fields} == expected_identifiers
        assert all(
            field["binding_status"] == (
                "candidate_unbound_xfa"
                if field["printed_identifier"] in expected_unbound_identifiers
                else "candidate_read_only_static"
                if field["printed_identifier"] in protected_entity_identifiers
                else "candidate_pure_xfa"
            )
            for field in semantic_fields
        )

        values = {}
        unsupported_choice_ids = set()
        unbound_field_ids = set()
        for index, field in enumerate(semantic_fields):
            if field["binding_status"] == "candidate_unbound_xfa":
                unbound_field_ids.add(field["field_id"])
                continue
            if field["binding_status"] == "candidate_read_only_static":
                continue
            value_type = field["value_type"]
            if value_type == "boolean":
                value = index % 2 == 0
            elif value_type == "date":
                value = "2025-12-31" if field["printed_identifier"] != "taxation_period_from" else "2025-01-01"
            elif value_type == "decimal":
                value = str(index + 1)
            elif value_type == "enum":
                verified_options = [
                    option for option in field["options"]
                    if option["mapping_status"] == "verified_pdfjs_rendered_option"
                    and option["option_value"] and not option["is_separator"]
                ]
                if field["printed_identifier"] in {
                    "reporting_entity_type", "reporting_method", "foreign_property_cost_band",
                }:
                    verified_options = field["options"]
                if not verified_options:
                    unsupported_choice_ids.add(field["field_id"])
                    continue
                value = verified_options[0]["option_value"]
            else:
                value = f"X{index}"
                if field.get("max_length"):
                    value = value[:field["max_length"]]
            values[field["field_id"]] = value

        blank = cli("read", "--pdf", template, "--database", database)
        assert blank.returncode == 0, blank.stderr
        blank_result = json.loads(blank.stdout)
        Draft202012Validator(json.loads(
            (ROOT / "specs/schemas/read-result.schema.json").read_text(encoding="utf-8")
        )).validate(blank_result)
        assert blank_result["status"] == "partial"
        blank_fields = {field["field_id"]: field for field in blank_result["fields"]}
        all_semantic_ids = {field["field_id"] for field in semantic_fields}
        assert all_semantic_ids <= set(blank_fields)
        assert len(all_semantic_ids) == 110
        # XFA's explicit default-off state is a known false value; it is not
        # reported as blank. This preserves the documented control semantics.
        for field in semantic_fields:
            field_id = field["field_id"]
            if field["binding_status"] == "candidate_unbound_xfa":
                assert blank_fields[field_id]["value_status"] == "explicit_no_bind"
                assert blank_fields[field_id]["value"] is None
            elif field["binding_status"] == "candidate_read_only_static":
                assert blank_fields[field_id]["value_status"] == "blank"
            elif field["value_type"] == "boolean":
                assert blank_fields[field_id]["value_status"] == "present"
                assert blank_fields[field_id]["value"] is False
            else:
                assert blank_fields[field_id]["value_status"] == "blank"

        values_path = tmp_path / f"t1135-all-values-{language}.json"
        values_path.write_text(json.dumps(values), encoding="utf-8")
        output = tmp_path / f"t1135-all-filled-{language}.pdf"
        filled = cli("fill", "--template", template, "--values", values_path,
                     "--output", output, "--form", "T1135", "--edition", T1135_EDITION,
                     "--language", language, "--database", database)
        assert filled.returncode == 0, filled.stderr
        fill_result = json.loads(filled.stdout)
        assert fill_result["status"] == "written_with_readback"
        assert fill_result["readback"] == values

        populated = cli("read", "--pdf", output, "--database", database)
        assert populated.returncode == 0, populated.stderr
        populated_result = json.loads(populated.stdout)
        Draft202012Validator(json.loads(
            (ROOT / "specs/schemas/read-result.schema.json").read_text(encoding="utf-8")
        )).validate(populated_result)
        assert populated_result["status"] == "partial"
        populated_fields = {field["field_id"]: field for field in populated_result["fields"]}
        assert all_semantic_ids <= set(populated_fields)
        assert {field_id: populated_fields[field_id]["value"] for field_id in values} == values
        for field_id in unbound_field_ids:
            assert populated_fields[field_id]["value_status"] == "explicit_no_bind"
            assert populated_fields[field_id]["value"] is None
        for field_id in unsupported_choice_ids:
            assert populated_fields[field_id]["value_status"] == "blank"
            assert populated_fields[field_id]["value"] is None
        assert len(values) == 40
        assert len(unsupported_choice_ids) == 12
        assert len(unbound_field_ids) == 44


def test_t1135_property_type_checkboxes_roundtrip_bilingually(tmp_path):
    expected_keys = {
        "property_type_funds", "property_type_indebtedness",
        "property_type_interests", "property_type_other_property",
        "property_type_property_held_in_canadian_account",
        "property_type_real_property", "property_type_shares",
    }
    for language, template in T1135_FIXTURES.items():
        database = tmp_path / f"t1135-property-checkboxes-{language}.sqlite"
        _ingest_fixture(template, database)
        contract = describe_form(database, "T1135", language, T1135_EDITION)
        fields = {
            field["printed_identifier"]: field
            for field in contract["semantic_fields"]
            if field["printed_identifier"].startswith("property_type_")
        }
        assert set(fields) == expected_keys
        assert all(field["value_type"] == "boolean" for field in fields.values())
        assert all(field["binding_status"] == "candidate_pure_xfa" for field in fields.values())
        values = {
            field["field_id"]: index % 2 == 0
            for index, field in enumerate(fields.values())
        }
        output = tmp_path / f"t1135-property-checkboxes-filled-{language}.pdf"
        values_path = tmp_path / f"t1135-property-checkboxes-values-{language}.json"
        values_path.write_text(json.dumps(values), encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "-m", "cra_forms", "fill", "--template", template,
             "--values", values_path, "--output", output,
             "--form", "T1135", "--edition", T1135_EDITION, "--language", language,
             "--database", database],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        assert result.returncode == 0, result.stderr
        assert json.loads(result.stdout)["readback"] == values
        readback = read_form(output, database, "T1135", T1135_EDITION, language, list(values))
        assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
        unfiltered = read_form(output, database, "T1135", T1135_EDITION, language)
        unfiltered_fields = {field["field_id"]: field for field in unfiltered["fields"]}
        assert set(values) <= set(unfiltered_fields)
        assert {field_id: unfiltered_fields[field_id]["value"] for field_id in values} == values

        # XFA exposes a third raw item, but it is not the declared default-off
        # state. Keep that value unresolved instead of interpreting it as false.
        first = next(iter(fields.values()))
        unsupported_state = tmp_path / f"t1135-property-state-2-{language}.pdf"
        fill_xfa_values(
            template, unsupported_state,
            {first["source_template_path"]: "2"},
        )
        state_read = read_form(
            unsupported_state, database, "T1135", T1135_EDITION, language,
            [first["field_id"]],
        )
        assert state_read["fields"][0]["value_status"] == "unsupported_state_mapping"


def test_t1135_amended_return_checkbox_roundtrip_bilingually(tmp_path):
    expected_labels = {
        "en": "If this is an amended return, tick this box.",
        "fr": "Si cette déclaration modifie une déclaration déjà produite, cochez cette case.",
    }
    for language, template in T1135_FIXTURES.items():
        database = tmp_path / f"t1135-amended-{language}.sqlite"
        _ingest_fixture(template, database)
        field = next(
            field for field in describe_form(database, "T1135", language, T1135_EDITION)["semantic_fields"]
            if field["printed_identifier"] == "amended_return"
        )
        assert field["value_type"] == "boolean"
        assert field["description"] == expected_labels[language]
        assert field["binding_status"] == "candidate_pure_xfa"

        for value in (True, False):
            output = tmp_path / f"t1135-amended-{language}-{value}.pdf"
            values_path = tmp_path / f"t1135-amended-{language}-{value}.json"
            values = {field["field_id"]: value}
            values_path.write_text(json.dumps(values), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-m", "cra_forms", "fill", "--template", template,
                 "--values", values_path, "--output", output, "--form", "T1135",
                 "--edition", T1135_EDITION, "--language", language,
                 "--database", database],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )
            assert result.returncode == 0, result.stderr
            assert json.loads(result.stdout)["readback"] == values
            readback = read_form(output, database, "T1135", T1135_EDITION, language)
            assert next(item for item in readback["fields"] if item["field_id"] == field["field_id"])["value"] is value

        unknown_state = tmp_path / f"t1135-amended-state-2-{language}.pdf"
        fill_xfa_values(template, unknown_state, {field["dataset_path_candidate"]: "2"})
        state_read = read_form(
            unknown_state, database, "T1135", T1135_EDITION, language, [field["field_id"]]
        )
        assert state_read["fields"][0]["value_status"] == "unsupported_state_mapping"


def test_t1135_first_row_text_and_amount_fields_roundtrip_bilingually(tmp_path):
    for language, template in T1135_FIXTURES.items():
        database = tmp_path / f"t1135-row1-{language}.sqlite"
        _ingest_fixture(template, database)

        def cli(*args):
            return subprocess.run(
                [sys.executable, "-m", "cra_forms", *map(str, args)],
                cwd=ROOT, capture_output=True, text=True, check=False,
            )

        described = cli(
            "describe", "--form", "T1135", "--edition", T1135_EDITION,
            "--language", language, "--database", database,
        )
        assert described.returncode == 0, described.stderr
        contract = json.loads(described.stdout)
        row_fields = [
            field for field in contract["semantic_fields"]
            if field["printed_identifier"].startswith("table")
            and field["value_type"] in {"text", "decimal"}
            and field["binding_status"] == "candidate_pure_xfa"
        ]
        assert len(row_fields) == 14
        assert all(field["value_type"] in {"text", "decimal"} for field in row_fields)
        assert all(".Row1." in field["source_template_path"] for field in row_fields)
        values = {
            field["field_id"]: (
                f"Example entity {index}" if field["value_type"] == "text"
                else f"{index + 1}.25"
            )
            for index, field in enumerate(row_fields)
        }
        values_path = tmp_path / f"row1-values-{language}.json"
        values_path.write_text(json.dumps(values), encoding="utf-8")
        output = tmp_path / f"t1135-row1-filled-{language}.pdf"
        filled = cli(
            "fill", "--template", template, "--values", values_path, "--output", output,
            "--form", "T1135", "--edition", T1135_EDITION, "--language", language,
            "--database", database,
        )
        assert filled.returncode == 0, filled.stderr
        assert json.loads(filled.stdout)["readback"] == values
        selected = [part for field_id in values for part in ("--field", field_id)]
        read = cli(
            "read", "--pdf", output, "--form", "T1135", "--edition", T1135_EDITION,
            "--language", language, "--database", database, *selected,
        )
        assert read.returncode == 0, read.stderr
        read_fields = json.loads(read.stdout)["fields"]
        assert {field["field_id"]: field["value"] for field in read_fields} == values


def test_t1135_part_a_top_country_choices_roundtrip_bilingually(tmp_path):
    for language, template in T1135_FIXTURES.items():
        database = tmp_path / f"t1135-part-a-countries-{language}.sqlite"
        _ingest_fixture(template, database)
        manifest = json.loads(template.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        contract = describe_form(database, "T1135", language, T1135_EDITION)
        keys = [f"part_a_country_code_{index}" for index in range(1, 4)]
        fields = {field["printed_identifier"]: field for field in contract["semantic_fields"]}
        assert all(key in fields for key in keys)
        assert all(fields[key]["value_type"] == "enum" for key in keys)

        # These selectors are fillable only after the rendered option order and
        # labels agree with the PDF's embedded XFA options.
        with sqlite3.connect(database) as db:
            for key in keys:
                field = fields[key]
                option_values = [row[0] for row in db.execute(
                    "SELECT option_value FROM field_options WHERE field_id=? AND sha256=? "
                    "ORDER BY option_index",
                    (field["field_id"], manifest["sha256"]),
                )]
                report = {
                    "renderer": "Mozilla PDF.js",
                    "renderer_version": "5.4.624",
                    "template_sha256": manifest["sha256"],
                    "input_sha256": hashlib.sha256(template.read_bytes()).hexdigest(),
                    "template_path": field["source_template_path"],
                    "field_label": field["description"],
                    "xfa_field_id": f"test-{key}",
                    "page_index": 0,
                    "bbox_page_top_left_pdf_points": [50.0, 100.0, 80.0, 12.0],
                    "page_size_pdf_points": [612.0, 792.0],
                    "geometry_coordinate_space": "xfa_page_top_left_pdf_points",
                    "css_pixels_per_pdf_point": 4 / 3,
                    "appearance_status": "visible_value_matched",
                    "rendered_options": [
                        {"value": value, "label": value, "selected": index == 0, "disabled": False}
                        for index, value in enumerate(option_values)
                    ],
                }
                report_path = tmp_path / f"{key}-{language}.json"
                report_path.write_text(json.dumps(report), encoding="utf-8")
                imported = ingest_pdfjs_xfa_geometry(database, report_path)
                assert imported["verified_option_count"] == len(option_values) - 1

        values = {fields[key]["field_id"]: value for key, value in zip(keys, ("USA", "FRA", "GBR"))}
        values_path = tmp_path / f"part-a-country-values-{language}.json"
        values_path.write_text(json.dumps(values), encoding="utf-8")
        output = tmp_path / f"t1135-part-a-countries-filled-{language}.pdf"
        filled = subprocess.run(
            [sys.executable, "-m", "cra_forms", "fill", "--template", template,
             "--values", values_path, "--output", output, "--form", "T1135",
             "--edition", T1135_EDITION, "--language", language, "--database", database],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        assert filled.returncode == 0, filled.stderr
        assert json.loads(filled.stdout)["readback"] == values
        readback = read_form(output, database, "T1135", T1135_EDITION, language, list(values))
        assert {field["field_id"]: field["value"] for field in readback["fields"]} == values


def test_xfa_geometry_report_import_is_pinned_and_exposed_to_readers(tmp_path):
    language = "en"
    template = T1135_FIXTURES[language]
    database = tmp_path / "t1135-geometry.sqlite"
    replay = ingest_tree(ROOT / "data/sources/t1135", database)
    assert replay["artifact_count"] == 2
    manifest = json.loads(template.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    contract = describe_form(database, "T1135", language, T1135_EDITION)
    field = next(
        item for item in contract["semantic_fields"]
        if item["printed_identifier"] == "taxation_period_from"
    )
    report = {
        "renderer": "Mozilla PDF.js",
        "renderer_version": "5.4.624",
        "template_sha256": manifest["sha256"],
        "input_sha256": hashlib.sha256(template.read_bytes()).hexdigest(),
        "template_path": field["source_template_path"],
        "field_label": field["description"],
        "xfa_field_id": "field14777",
        "page_index": 0,
        "bbox_page_top_left_pdf_points": [314.0, 368.0, 116.0, 12.0],
        "page_size_pdf_points": [612.0, 792.0],
        "geometry_coordinate_space": "xfa_page_top_left_pdf_points",
        "css_pixels_per_pdf_point": 4 / 3,
        "appearance_status": "visible_value_matched",
    }
    report_path = tmp_path / "geometry.json"
    report_path.write_text(json.dumps(report), encoding="utf-8")
    for _ in range(2):
        imported = subprocess.run(
            [sys.executable, "-m", "cra_forms", "ingest-xfa-geometry",
             "--database", str(database), "--report", str(report_path)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        assert imported.returncode == 0, imported.stderr
        assert json.loads(imported.stdout)["status"] == "geometry_candidate_imported"

    # Reprocessing the same immutable artifact rebuilds raw XFA rows. Its
    # hash-pinned rendered evidence must survive that refresh and avoid an FK
    # failure from the geometry-to-instance relationship.
    _ingest_fixture(template, database)
    pinned_report_count = sum(
        len(json.loads(path.read_text(encoding="utf-8")).get("xfa_rendered_geometry_reports", []))
        for path in (ROOT / "data/sources/t1135").glob("*.manifest.json")
    )
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT count(*) FROM xfa_rendered_geometry").fetchone()[0] == pinned_report_count
    readback = read_form(
        template, database, "T1135", T1135_EDITION, language, [field["field_id"]],
    )
    evidence = readback["fields"][0]["evidence"][0]
    assert evidence["page_index"] == 0
    assert evidence["bbox"] == [314.0, 368.0, 430.0, 380.0]
    assert evidence["coordinate_space"] == "xfa_page_top_left_pdf_points"
    described = describe_form(database, "T1135", language, T1135_EDITION)
    described_field = next(
        item for item in described["semantic_fields"] if item["field_id"] == field["field_id"]
    )
    assert described_field["xfa_geometry"][0]["page_width_points"] == 612.0
    artifact = described["artifacts"][0]
    assert artifact["coverage"]["counts"]["xfa_rendered_geometry_records"] == 52
    assert artifact["coverage"]["counts"]["xfa_fields_with_rendered_geometry"] == 52


def test_rendered_xfa_choice_options_are_verified_before_enum_fill(tmp_path):
    template = T1135_FIXTURES["en"]
    database = tmp_path / "t1135-country-options.sqlite"
    _ingest_fixture(template, database)
    contract = describe_form(database, "T1135", "en", T1135_EDITION)
    field = next(
        item for item in contract["semantic_fields"]
        if item["printed_identifier"] == "table1_row1_cell2"
    )
    with sqlite3.connect(database) as db:
        raw_options = db.execute(
            "SELECT option_value FROM field_options WHERE sha256=? AND template_path=? "
            "ORDER BY option_index",
            (json.loads(template.with_suffix(".manifest.json").read_text())["sha256"],
             field["source_template_path"]),
        ).fetchall()
    rendered_options = [
        {"value": row[0], "label": row[0], "selected": index == 0, "disabled": False}
        for index, row in enumerate(raw_options)
    ]
    manifest = json.loads(template.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    report = {
        "renderer": "Mozilla PDF.js",
        "renderer_version": "5.4.624",
        "template_sha256": manifest["sha256"],
        "input_sha256": hashlib.sha256(template.read_bytes()).hexdigest(),
        "template_path": field["source_template_path"],
        "field_label": field["description"],
        "xfa_field_id": "field-country-options",
        "page_index": 1,
        "bbox_page_top_left_pdf_points": [50.0, 100.0, 80.0, 12.0],
        "page_size_pdf_points": [612.0, 792.0],
        "geometry_coordinate_space": "xfa_page_top_left_pdf_points",
        "css_pixels_per_pdf_point": 4 / 3,
        "appearance_status": "visible_value_matched",
        "rendered_options": rendered_options,
    }
    report_path = tmp_path / "country-options.json"
    report_path.write_text(json.dumps(report), encoding="utf-8")

    invalid_report = {**report, "rendered_options": list(rendered_options)}
    invalid_report["rendered_options"][1] = {
        **invalid_report["rendered_options"][1], "value": "NOT-SOURCE-VALUE",
    }
    invalid_path = tmp_path / "country-options-invalid.json"
    invalid_path.write_text(json.dumps(invalid_report), encoding="utf-8")
    failed = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest-xfa-geometry", "--database", database,
         "--report", invalid_path], cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert failed.returncode != 0
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT count(*) FROM xfa_rendered_geometry WHERE template_path=?",
            (field["source_template_path"],),
        ).fetchone()[0] == 0
        assert db.execute(
            "SELECT count(*) FROM field_options WHERE sha256=? AND template_path=? "
            "AND mapping_status='verified_pdfjs_rendered_option'",
            (manifest["sha256"], field["source_template_path"]),
        ).fetchone()[0] == 0

    imported = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest-xfa-geometry", "--database", database,
         "--report", report_path], cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert imported.returncode == 0, imported.stderr
    assert json.loads(imported.stdout)["verified_option_count"] == len(raw_options) - 1
    described = describe_form(database, "T1135", "en", T1135_EDITION)
    mapped_field = next(item for item in described["semantic_fields"] if item["field_id"] == field["field_id"])
    assert all(option["mapping_status"] == "verified_pdfjs_rendered_option" for option in mapped_field["options"])
    assert all(option["option_value"] == option["option_label"] for option in mapped_field["options"][1:])

    values_path = tmp_path / "country-code.json"
    values_path.write_text(json.dumps({field["field_id"]: "USA"}), encoding="utf-8")
    output = tmp_path / "country-code-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill", "--template", template,
         "--values", values_path, "--output", output, "--form", "T1135",
         "--edition", T1135_EDITION, "--language", "en", "--database", database],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert filled.returncode == 0, filled.stderr
    assert json.loads(filled.stdout)["readback"] == {field["field_id"]: "USA"}
    read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read", "--pdf", output,
         "--form", "T1135", "--edition", T1135_EDITION, "--language", "en",
         "--database", database, "--field", field["field_id"]],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert read.returncode == 0, read.stderr
    assert json.loads(read.stdout)["fields"][0]["value"] == "USA"
