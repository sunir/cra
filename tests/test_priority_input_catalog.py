from __future__ import annotations

import sqlite3
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_priority_catalog_includes_bilingual_2025_t1_return_and_noa_profile(tmp_path: Path) -> None:
    database = tmp_path / "priority-inputs.sqlite"
    command = [str(ROOT / "tools/build-priority-input-catalog.sh"), str(database)]
    completed = subprocess.run(
        command,
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert completed.returncode == 0, completed.stderr + completed.stdout

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute("SELECT count(*) FROM forms").fetchone() == (7,)
        assert db.execute("SELECT count(*) FROM artifacts").fetchone() == (14,)
        assert db.execute("SELECT count(*) FROM semantic_fields").fetchone() == (1153,)
        for form_id, expected_fields in (("T4SUM", 27), ("T4ASUM", 33), ("T5SUM", 32)):
            assert db.execute(
                "SELECT count(*) FROM semantic_fields WHERE form_id=?", (form_id,),
            ).fetchone() == (expected_fields,)
        assert db.execute(
            "SELECT count(*) FROM semantic_fields WHERE form_id='T776'"
        ).fetchone() == (462,)
        assert db.execute(
            "SELECT count(*) FROM semantic_fields WHERE form_id='T1032'"
        ).fetchone() == (59,)
        assert db.execute(
            "SELECT l.language,count(*) FROM field_localizations l "
            "JOIN semantic_fields s USING(field_id) WHERE s.form_id='T1032' "
            "GROUP BY l.language ORDER BY l.language"
        ).fetchall() == [("en", 59), ("fr", 59)]
        assert db.execute(
            "SELECT language,capability,status FROM edition_capabilities c "
            "JOIN editions e USING(edition_id) WHERE e.form_id='T776' "
            "ORDER BY language,capability"
        ).fetchall() == [
            ("en", "fill", "supported"), ("en", "read", "supported"),
            ("fr", "fill", "supported"), ("fr", "read", "supported"),
        ]
        assert db.execute(
            "SELECT language,capability,status FROM edition_capabilities c "
            "JOIN editions e USING(edition_id) WHERE e.form_id='T1032' "
            "ORDER BY language,capability"
        ).fetchall() == [
            ("en", "fill", "supported"), ("en", "read", "supported"),
            ("fr", "fill", "supported"), ("fr", "read", "supported"),
        ]
        for form_id in ("T4SUM", "T4ASUM", "T5SUM"):
            assert db.execute(
                "SELECT language,capability,status FROM edition_capabilities c "
                "JOIN editions e USING(edition_id) WHERE e.form_id=? "
                "ORDER BY language,capability", (form_id,),
            ).fetchall() == [
                ("en", "fill", "supported"), ("en", "read", "supported"),
                ("fr", "fill", "supported"), ("fr", "read", "supported"),
            ]
        assert db.execute(
            "SELECT l.language,count(*) FROM field_localizations l "
            "JOIN semantic_fields s USING(field_id) WHERE s.form_id='T776' "
            "GROUP BY l.language ORDER BY l.language"
        ).fetchall() == [("en", 462), ("fr", 462)]
        rent_labels = {}
        for row in range(1, 4):
            rent_labels[(f"rental_property_{row}_gross_rents_short_term_rentals", "en")] = (
                f"Gross rents for short-term rentals. Row {row}."
            )
            rent_labels[(f"rental_property_{row}_gross_rents_all_units", "en")] = (
                f"Gross rents for all units. Row {row}."
            )
            rent_labels[(f"rental_property_{row}_gross_rents_short_term_rentals", "fr")] = (
                f"Loyers bruts pour les locations à court terme. Rangée {row}."
            )
            rent_labels[(f"rental_property_{row}_gross_rents_all_units", "fr")] = (
                f"Loyers bruts pour tous les logements. Rangée {row}."
            )
        rent_rows = db.execute(
            "SELECT s.printed_identifier,s.value_type,l.language,l.description,"
            "b.binding_status,b.pdf_match_status,count(DISTINCT w.widget_index) "
            "FROM semantic_fields s JOIN field_localizations l USING(field_id) "
            "JOIN field_bindings b ON b.field_id=s.field_id AND b.sha256=l.sha256 "
            "LEFT JOIN field_binding_widgets w ON w.field_id=b.field_id AND w.sha256=b.sha256 "
            "WHERE s.form_id='T776' AND s.printed_identifier LIKE 'rental_property_%_gross_rents_%' "
            "GROUP BY 1,2,3,4,5,6 ORDER BY 1,3"
        ).fetchall()
        assert {
            (row[0], row[2]): (row[1], row[3], row[4], row[5], row[6])
            for row in rent_rows
        } == {
            identity: ("decimal", label, "candidate_acroform_only", "unique_exact_path", 1)
            for identity, label in rent_labels.items()
        }
        assert db.execute(
            "SELECT s.value_type,l.language,l.description,b.binding_status,"
            "b.pdf_match_status,count(DISTINCT w.widget_index) "
            "FROM semantic_fields s JOIN field_localizations l USING(field_id) "
            "JOIN field_bindings b ON b.field_id=s.field_id AND b.sha256=l.sha256 "
            "LEFT JOIN field_binding_widgets w ON w.field_id=b.field_id AND w.sha256=b.sha256 "
            "WHERE s.form_id='T776' AND s.identifier_kind='field_key' "
            "AND s.printed_identifier='capital_cost_allowance_area_a_amount_ii' "
            "GROUP BY 1,2,3,4,5 ORDER BY 2"
        ).fetchall() == [
            ("decimal", "en", "Amount ii. Total capital cost allowance claim for the year. "
             "Total of column 23. Enter on line 9936 of Part 4 amount ii minus any personal "
             "part and any capital cost allowance for business-use-of-home expenses.",
             "candidate_acroform_only", "unique_exact_path", 1),
            ("decimal", "fr", "Montant ii. Total de la déduction pour amortissement pour "
             "l'année. Total de la colonne 23. Inscrivez à la ligne 9936 de la partie 4 le "
             "montant ii moins toute partie personnelle et toute déduction pour amortissement "
             "pour les frais d'utilisation de la résidence aux fins de l'entreprise.",
             "candidate_acroform_only", "unique_exact_path", 1),
        ]
        assert db.execute(
            "SELECT s.value_type,l.language,l.description,b.binding_status,"
            "b.pdf_match_status,count(DISTINCT w.widget_index) "
            "FROM semantic_fields s JOIN field_localizations l USING(field_id) "
            "JOIN field_bindings b ON b.field_id=s.field_id AND b.sha256=l.sha256 "
            "LEFT JOIN field_binding_widgets w ON w.field_id=b.field_id AND w.sha256=b.sha256 "
            "WHERE s.form_id='T776' AND s.identifier_kind='line' "
            "AND s.printed_identifier='9936' AND s.occurrence=0 "
            "GROUP BY 1,2,3,4,5 ORDER BY 2"
        ).fetchall() == [
            ("decimal", "en", "Line 9936. Total capital cost allowance claim for the year. "
             "Amount ii from Area A minus any personal part of CCA, and any CCA for "
             "business-use-of-home expenses.", "candidate_acroform_only", "unique_exact_path", 1),
            ("decimal", "fr", "Ligne 9936. Total de la déduction pour amortissement pour "
             "l'année. Montant ii de la partie A moins toute partie personnelle de déduction "
             "pour amortissement et toute déduction pour amortissement pour les frais "
             "d'utilisation de la résidence aux fins de l'entreprise.",
             "candidate_acroform_only", "unique_exact_path", 1),
        ]
        area_a_cells = db.execute(
            "SELECT s.printed_identifier,s.value_type,l.language,l.description,"
            "b.dataset_match_status,b.binding_status,b.pdf_match_status,count(DISTINCT w.widget_index) "
            "FROM semantic_fields s JOIN field_localizations l USING(field_id) "
            "JOIN field_bindings b ON b.field_id=s.field_id AND b.sha256=l.sha256 "
            "LEFT JOIN field_binding_widgets w ON w.field_id=b.field_id AND w.sha256=b.sha256 "
            "WHERE s.form_id='T776' AND s.printed_identifier IN "
            "('capital_cost_allowance_area_a_class_number_row_1', "
            "'capital_cost_allowance_area_a_ucc_start_of_year_row_1', "
            "'capital_cost_allowance_area_a_cost_of_additions_row_1', "
            "'capital_cost_allowance_area_a_dieps_cost_of_additions_row_1', "
            "'capital_cost_allowance_area_a_proceeds_of_dispositions_row_1', "
            "'capital_cost_allowance_area_a_dieps_proceeds_of_dispositions_row_1', "
            "'capital_cost_allowance_area_a_ucc_after_additions_and_dispositions_row_1', "
            "'capital_cost_allowance_area_a_ucc_of_dieps_row_1', "
            "'capital_cost_allowance_area_a_immediate_expensing_for_dieps_row_1') "
            "GROUP BY 1,2,3,4,5,6,7 ORDER BY 1,3"
        ).fetchall()
        assert area_a_cells == [
            ("capital_cost_allowance_area_a_class_number_row_1", "text", "en",
             "Class number (row 1)", "unique_name_candidate", "candidate", "unique_exact_path", 1),
            ("capital_cost_allowance_area_a_class_number_row_1", "text", "fr",
             "Numéro de la catégorie (rangée 1)", "unique_name_candidate", "candidate", "unique_exact_path", 1),
            ("capital_cost_allowance_area_a_cost_of_additions_row_1", "decimal", "en",
             "Cost of additions in the year (see Areas B and C below) (row 1)",
             "explicit_no_bind", "candidate_acroform_only", "unique_exact_path", 1),
            ("capital_cost_allowance_area_a_cost_of_additions_row_1", "decimal", "fr",
             "Coût des acquisitions de l'année (consultez les sections B et C ci-dessous) (rangée 1)",
             "explicit_no_bind", "candidate_acroform_only", "unique_exact_path", 1),
            ("capital_cost_allowance_area_a_dieps_cost_of_additions_row_1", "decimal", "en",
             "Cost of additions from column 3 that are DIEPs (property must be available for use before 2025) (row 1)",
             "unique_name_candidate", "candidate", "unique_exact_path", 1),
            ("capital_cost_allowance_area_a_dieps_cost_of_additions_row_1", "decimal", "fr",
             "Coût des acquisitions de la colonne 3 qui sont des BPCID (les biens doivent être prêts à être mis en service avant 2025) (rangée 1)",
             "unique_name_candidate", "candidate", "unique_exact_path", 1),
            ("capital_cost_allowance_area_a_dieps_proceeds_of_dispositions_row_1", "decimal", "en",
             "Proceeds of dispositions of DIEP (enter amount from col. 5 that relates to DIEP from col. 4) (row 1)",
             "explicit_no_bind", "candidate_acroform_only", "unique_exact_path", 1),
            ("capital_cost_allowance_area_a_dieps_proceeds_of_dispositions_row_1", "decimal", "fr",
             "Produits de disposition de BPCID (inscrivez le montant de la col. 5 qui se rapporte aux BPCID de la col. 4) (rangée 1)",
             "explicit_no_bind", "candidate_acroform_only", "unique_exact_path", 1),
            ("capital_cost_allowance_area_a_immediate_expensing_for_dieps_row_1", "decimal", "en",
             "Immediate expensing amount for DIEPs (row 1)",
             "explicit_no_bind", "candidate_acroform_only", "unique_exact_path", 1),
            ("capital_cost_allowance_area_a_immediate_expensing_for_dieps_row_1", "decimal", "fr",
             "Passation en charges immédiate pour les BPCID (rangée 1)",
             "explicit_no_bind", "candidate_acroform_only", "unique_exact_path", 1),
            ("capital_cost_allowance_area_a_proceeds_of_dispositions_row_1", "decimal", "en",
             "Proceeds of dispositions in the year (see Areas D and E below) (row 1)",
             "explicit_no_bind", "candidate_acroform_only", "unique_exact_path", 1),
            ("capital_cost_allowance_area_a_proceeds_of_dispositions_row_1", "decimal", "fr",
             "Produit des dispositions de l'année (consultez les sections D et E ci-dessous) (rangée 1)",
             "explicit_no_bind", "candidate_acroform_only", "unique_exact_path", 1),
            ("capital_cost_allowance_area_a_ucc_after_additions_and_dispositions_row_1", "decimal", "en",
             "UCC after additions and dispositions (col. 2 plus col. 3 minus col. 5) (row 1)",
             "unique_name_candidate", "candidate", "unique_exact_path", 1),
            ("capital_cost_allowance_area_a_ucc_after_additions_and_dispositions_row_1", "decimal", "fr",
             "FNACC après les acquisitions et les dispositions (col. 2 plus col. 3 moins col. 5) (rangée 1)",
             "unique_name_candidate", "candidate", "unique_exact_path", 1),
            ("capital_cost_allowance_area_a_ucc_of_dieps_row_1", "decimal", "en",
             "UCC of DIEP (col. 4 minus col. 6) (row 1)",
             "unique_name_candidate", "candidate", "unique_exact_path", 1),
            ("capital_cost_allowance_area_a_ucc_of_dieps_row_1", "decimal", "fr",
             "FNACC des BPCID (col. 4 moins col. 6) (rangée 1)",
             "unique_name_candidate", "candidate", "unique_exact_path", 1),
            ("capital_cost_allowance_area_a_ucc_start_of_year_row_1", "decimal", "en",
             "Undepreciated capital cost (UCC) at the start of the year (row 1)",
             "explicit_no_bind", "candidate_acroform_only", "unique_exact_path", 1),
            ("capital_cost_allowance_area_a_ucc_start_of_year_row_1", "decimal", "fr",
             "Fraction non amortie du coût en capital (FNACC) au début de l'année (rangée 1)",
             "explicit_no_bind", "candidate_acroform_only", "unique_exact_path", 1),
        ]
        row2_labels = {
            "capital_cost_allowance_area_a_class_number_row_2": (
                "text", "Class number (row 2)", "Numéro de la catégorie (rangée 2)", "unique_name_candidate", "candidate"),
            "capital_cost_allowance_area_a_ucc_start_of_year_row_2": (
                "decimal", "Undepreciated capital cost (UCC) at the start of the year (row 2)",
                "Fraction non amortie du coût en capital (FNACC) au début de l'année (rangée 2)", "explicit_no_bind", "candidate_acroform_only"),
            "capital_cost_allowance_area_a_cost_of_additions_row_2": (
                "decimal", "Cost of additions in the year (see Areas B and C below) (row 2)",
                "Coût des acquisitions de l'année (consultez les sections B et C ci-dessous) (rangée 2)", "explicit_no_bind", "candidate_acroform_only"),
            "capital_cost_allowance_area_a_dieps_cost_of_additions_row_2": (
                "decimal", "Cost of additions from column 3 that are DIEPs (property must be available for use before 2025) (row 2)",
                "Coût des acquisitions de la colonne 3 qui sont des BPCID (les biens doivent être prêts à être mis en service avant 2025) (rangée 2)", "unique_name_candidate", "candidate"),
            "capital_cost_allowance_area_a_dieps_proceeds_of_dispositions_row_2": (
                "decimal", "Proceeds of dispositions of DIEP (enter amount from col. 5 that relates to DIEP from col. 4) (row 2)",
                "Produits de disposition de BPCID (inscrivez le montant de la col. 5 qui se rapporte aux BPCID de la col. 4) (rangée 2)", "explicit_no_bind", "candidate_acroform_only"),
            "capital_cost_allowance_area_a_immediate_expensing_for_dieps_row_2": (
                "decimal", "Immediate expensing amount for DIEPs (row 2)",
                "Passation en charges immédiate pour les BPCID (rangée 2)", "explicit_no_bind", "candidate_acroform_only"),
            "capital_cost_allowance_area_a_proceeds_of_dispositions_row_2": (
                "decimal", "Proceeds of dispositions in the year (see Areas D and E below) (row 2)",
                "Produit des dispositions de l'année (consultez les sections D et E ci-dessous) (rangée 2)", "explicit_no_bind", "candidate_acroform_only"),
            "capital_cost_allowance_area_a_ucc_after_additions_and_dispositions_row_2": (
                "decimal", "UCC after additions and dispositions (col. 2 plus col. 3 minus col. 5) (row 2)",
                "FNACC après les acquisitions et les dispositions (col. 2 plus col. 3 moins col. 5) (rangée 2)", "unique_name_candidate", "candidate"),
            "capital_cost_allowance_area_a_ucc_of_dieps_row_2": (
                "decimal", "UCC of DIEP (col. 4 minus col. 6) (row 2)",
                "FNACC des BPCID (col. 4 moins col. 6) (rangée 2)", "unique_name_candidate", "candidate"),
        }
        row2_cells = db.execute(
            "SELECT s.printed_identifier,s.value_type,l.language,l.description,"
            "b.dataset_match_status,b.binding_status,b.pdf_match_status,count(DISTINCT w.widget_index) "
            "FROM semantic_fields s JOIN field_localizations l USING(field_id) "
            "JOIN field_bindings b ON b.field_id=s.field_id AND b.sha256=l.sha256 "
            "LEFT JOIN field_binding_widgets w ON w.field_id=b.field_id AND w.sha256=b.sha256 "
            "WHERE s.form_id='T776' AND s.printed_identifier IN (" + ",".join("?" for _ in row2_labels) + ") "
            "GROUP BY 1,2,3,4,5,6,7 ORDER BY 1,3",
            tuple(row2_labels),
        ).fetchall()
        expected_row2_cells = []
        for key in sorted(row2_labels):
            value_type, en_description, fr_description, dataset_status, binding_status = row2_labels[key]
            for language, description in (("en", en_description), ("fr", fr_description)):
                expected_row2_cells.append((
                    key, value_type, language, description, dataset_status, binding_status,
                    "unique_exact_path", 1,
                ))
        assert row2_cells == expected_row2_cells
        row3_labels = {
            key.replace("_row_2", "_row_3"): (
                value_type,
                en_description.replace("(row 2)", "(row 3)"),
                fr_description.replace("(rangée 2)", "(rangée 3)"),
                dataset_status,
                binding_status,
            )
            for key, (value_type, en_description, fr_description, dataset_status, binding_status)
            in row2_labels.items()
        }
        # Column 4 differs across editions: English has no dataset binding, French does.
        row3_cells = db.execute(
            "SELECT s.printed_identifier,s.value_type,l.language,l.description,"
            "b.dataset_match_status,b.binding_status,b.pdf_match_status,count(DISTINCT w.widget_index) "
            "FROM semantic_fields s JOIN field_localizations l USING(field_id) "
            "JOIN field_bindings b ON b.field_id=s.field_id AND b.sha256=l.sha256 "
            "LEFT JOIN field_binding_widgets w ON w.field_id=b.field_id AND w.sha256=b.sha256 "
            "WHERE s.form_id='T776' AND s.printed_identifier IN (" + ",".join("?" for _ in row3_labels) + ") "
            "GROUP BY 1,2,3,4,5,6,7 ORDER BY 1,3",
            tuple(row3_labels),
        ).fetchall()
        expected_row3_cells = []
        for key in sorted(row3_labels):
            value_type, en_description, fr_description, dataset_status, binding_status = row3_labels[key]
            for language, description in (("en", en_description), ("fr", fr_description)):
                localized_dataset_status = dataset_status
                localized_binding_status = binding_status
                if key == "capital_cost_allowance_area_a_dieps_cost_of_additions_row_3":
                    localized_dataset_status = (
                        "explicit_no_bind" if language == "en" else "unique_name_candidate"
                    )
                    localized_binding_status = (
                        "candidate_acroform_only" if language == "en" else "candidate"
                    )
                expected_row3_cells.append((
                    key, value_type, language, description,
                    localized_dataset_status, localized_binding_status,
                    "unique_exact_path", 1,
                ))
        assert row3_cells == expected_row3_cells
        cca_rules = db.execute(
            "SELECT r.rule_kind,r.logic_status,l.language,l.source_page_index,l.rule_text,"
            "l.localization_status,f.source_identifier,f.target_form_id,f.target_identifier,"
            "f.target_identifier_kind,f.relationship,rt.target_form_id_candidate,"
            "rt.relationship,rt.resolution_status "
            "FROM rules r JOIN rule_localizations l USING(rule_id) "
            "JOIN field_references f ON f.sha256=l.sha256 "
            "AND f.source_template_path=l.source_template_path "
            "JOIN rule_targets rt USING(rule_id) "
            "WHERE r.form_id='T776' AND r.edition_id='T776-2025' "
            "AND r.extraction_method='manifest-reviewed-written-rule-v1' "
            "AND l.source_template_path LIKE '%AreaA_Frm_Lnii_inpt' "
            "ORDER BY l.language"
        ).fetchall()
        assert cca_rules == [
            ("calculation_instruction", "written_only", "en", 2,
             "Total CCA claim for the year: 10 Total of column 23 (enter on line 9936 of "
             "Part 4 amount ii minus any personal part and any CCA for business-use-of-home expenses",
             "source_text_candidate", "capital_cost_allowance_area_a_amount_ii", "T776", "9936",
             "line", "writes_to", "T776", "writes_to", "catalogued"),
            ("calculation_instruction", "written_only", "fr", 2,
             "Total de la DPA pour l'année : 10 Total de la colonne 23 (inscrivez à la ligne "
             "9936 de la partie 4 le montant ii moins toute partie personnelle et toute DPA "
             "pour les frais d'utilisation de la résidence aux fins de l'entreprise",
             "source_text_candidate", "capital_cost_allowance_area_a_amount_ii", "T776", "9936",
             "line", "writes_to", "T776", "writes_to", "catalogued"),
        ]
        assert db.execute(
            "SELECT edition_id,language FROM edition_localizations "
            "WHERE edition_id='5000-R-2025-select-provinces' ORDER BY language"
        ).fetchall() == [
            ("5000-R-2025-select-provinces", "en"),
            ("5000-R-2025-select-provinces", "fr"),
        ]
        assert db.execute(
            "SELECT language,purpose FROM form_localizations WHERE form_id='5000-R' ORDER BY language"
        ).fetchall() == [
            ("en", "For the current tax year, if you were a resident of Saskatchewan, Manitoba, New Brunswick, Nova Scotia, or Prince Edward Island, use this return to report income, claim deductions and credits and determine any refund or balance owing. For previous years, find out, in the table below, if you must use this return for your province or territory."),
            ("fr", "Pour l’année d’imposition en cours, si vous étiez résident de la Saskatchewan, du Manitoba, du Nouveau-Brunswick, de la Nouvelle-Écosse ou de l’Île-du-Prince-Édouard, utilisez cette déclaration pour déclarer vos revenus, demander des déductions et des crédits et déterminer tout remboursement ou solde dû. Pour les années précédentes, vérifiez si vous devez utiliser cette déclaration selon votre province ou territoire dans le tableau ci-dessous."),
        ]
        assert db.execute(
            "SELECT s.identifier_kind,count(*) FROM semantic_fields s "
            "WHERE s.form_id='5000-R' GROUP BY s.identifier_kind ORDER BY s.identifier_kind"
        ).fetchall() == [("field_key", 30), ("line", 238)]
        assert db.execute(
            "SELECT l.language,count(*) FROM field_localizations l "
            "JOIN semantic_fields s USING(field_id) WHERE s.form_id='5000-R' "
            "GROUP BY l.language ORDER BY l.language"
        ).fetchall() == [("en", 268), ("fr", 268)]
        assert db.execute(
            "SELECT language,capability,status FROM edition_capabilities "
            "WHERE edition_id='5000-R-2025-select-provinces' "
            "AND capability IN ('read','fill') ORDER BY language,capability"
        ).fetchall() == [
            ("en", "fill", "supported"), ("en", "read", "supported"),
            ("fr", "fill", "supported"), ("fr", "read", "supported"),
        ]
        assert db.execute(
            "SELECT count(*) FROM semantic_fields WHERE form_id='5006-R'"
        ).fetchone() == (272,)
        assert db.execute(
            "SELECT l.language,count(*) FROM field_localizations l "
            "JOIN semantic_fields s USING(field_id) WHERE s.form_id='5006-R' "
            "GROUP BY l.language ORDER BY l.language"
        ).fetchall() == [("en", 272), ("fr", 272)]
        assert db.execute(
            "SELECT language,capability,status FROM edition_capabilities c "
            "JOIN editions e USING(edition_id) WHERE e.form_id='5006-R' "
            "AND capability IN ('read','fill') ORDER BY language,capability"
        ).fetchall() == [
            ("en", "fill", "supported"), ("en", "read", "supported"),
            ("fr", "fill", "supported"), ("fr", "read", "supported"),
        ]
        assert db.execute(
            "SELECT count(*) FROM document_layout_fields WHERE profile_id='T1-NOA-INDIVIDUAL'"
        ).fetchone() == (24,)

    # A rerun must reproduce manifest state instead of retaining a semantic row
    # that is no longer declared by the source manifests.
    with sqlite3.connect(database) as db:
        db.execute(
            "INSERT INTO semantic_fields(field_id,form_id,edition_id,identifier_kind,"
            "printed_identifier,occurrence,value_type,normalization_status,method_version) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            ("T776:T776-2025:field_key:stale_build_sentinel:0:text", "T776", "T776-2025",
             "field_key", "stale_build_sentinel", 0, "text", "candidate", "test-stale-row"),
        )

    rebuilt = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
    assert rebuilt.returncode == 0, rebuilt.stderr + rebuilt.stdout
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute("SELECT count(*) FROM semantic_fields").fetchone() == (1153,)
        assert db.execute(
            "SELECT count(*) FROM semantic_fields WHERE printed_identifier='stale_build_sentinel'"
        ).fetchone() == (0,)
