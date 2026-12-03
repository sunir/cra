"""SQLite catalog schema upgrades that preserve existing records."""

import sqlite3
from pathlib import Path

from cra_forms.ingest import _initialize


def test_initialize_adds_native_accessible_labels_to_existing_xfa_rows(tmp_path):
    database = tmp_path / "legacy-xfa-labels.sqlite"
    schema = Path(__file__).parents[1].joinpath("cra_forms/schema.sql").read_text(encoding="utf-8")
    schema = "\n".join(
        line for line in schema.splitlines() if "native_accessible_label TEXT" not in line
    )
    with sqlite3.connect(database) as db:
        db.executescript(schema)
        _initialize(db)
        for table in ("xfa_fields", "xfa_field_instances"):
            columns = {row[1] for row in db.execute(f"PRAGMA table_info({table})")}
            assert "native_accessible_label" in columns


def test_initialize_adds_signature_policy_metadata_to_existing_artifacts(tmp_path):
    database = tmp_path / "legacy-artifacts.sqlite"
    schema = Path(__file__).parents[1].joinpath("cra_forms/schema.sql").read_text(encoding="utf-8")
    schema = "\n".join(
        line for line in schema.splitlines()
        if "signature_status TEXT" not in line and "signature_evidence_json TEXT" not in line
    )
    with sqlite3.connect(database) as db:
        db.executescript(schema)
        _initialize(db)
        columns = {row[1] for row in db.execute("PRAGMA table_info(artifacts)")}
        assert {"signature_status", "signature_evidence_json"} <= columns
        db.execute("INSERT INTO forms(form_id, family, role) VALUES ('T2', 'T2', 'return')")
        db.execute(
            "INSERT INTO editions(edition_id, form_id, applicability) VALUES ('T2-legacy', 'T2', 'legacy')"
        )
        db.execute(
            "INSERT INTO artifacts(sha256, edition_id, source_url, language, byte_size, media_type, "
            "has_xfa, page_count, field_count, widget_count) "
            "VALUES (?, 'T2-legacy', 'https://example.test/form.pdf', 'en', 1, 'application/pdf', 0, 1, 0, 0)",
            ("a" * 64,),
        )
        assert db.execute(
            "SELECT signature_status, signature_evidence_json FROM artifacts WHERE sha256=?",
            ("a" * 64,),
        ).fetchone() == ("not_assessed", "[]")


def test_initialize_makes_semantic_printed_identifier_nullable_and_preserves_foreign_keys(tmp_path):
    database = tmp_path / "legacy-semantic-identifier.sqlite"
    schema = Path(__file__).parents[1].joinpath("cra_forms/schema.sql").read_text(encoding="utf-8")
    marker = "CREATE TABLE IF NOT EXISTS semantic_fields ("
    start = schema.index(marker)
    end = schema.index("\n);", start) + 3
    legacy_table = schema[start:end].replace("printed_identifier TEXT,", "printed_identifier TEXT NOT NULL,")
    schema = schema[:start] + legacy_table + schema[end:]
    with sqlite3.connect(database) as db:
        db.executescript(schema)
        db.execute("INSERT INTO forms(form_id, family, role) VALUES ('5000-S3', 'T1', 'schedule')")
        db.execute(
            "INSERT INTO editions(edition_id, form_id, applicability) "
            "VALUES ('5000-S3-2025', '5000-S3', 'Ontario 2025')"
        )
        db.execute(
            "INSERT INTO semantic_fields(field_id, form_id, edition_id, identifier_kind, "
            "printed_identifier, occurrence, value_type, normalization_status, method_version) "
            "VALUES ('existing-line', '5000-S3', '5000-S3-2025', 'line', '17905', 0, "
            "'boolean', 'candidate', 'legacy-v1')"
        )
        db.execute("CREATE TABLE semantic_child(field_id TEXT REFERENCES semantic_fields(field_id))")
        db.execute("INSERT INTO semantic_child VALUES ('existing-line')")
        _initialize(db)

        columns = {row[1]: row for row in db.execute("PRAGMA table_info(semantic_fields)")}
        assert columns["printed_identifier"][3] == 0
        assert db.execute(
            "SELECT printed_identifier, method_version FROM semantic_fields WHERE field_id='existing-line'"
        ).fetchone() == ('17905', 'legacy-v1')
        db.execute(
            "INSERT INTO semantic_fields(field_id, form_id, edition_id, identifier_kind, "
            "printed_identifier, occurrence, value_type, normalization_status, method_version) "
            "VALUES ('transaction-detail', '5000-S3', '5000-S3-2025', 'field', NULL, 0, "
            "'text', 'candidate', 'new-v1')"
        )
        assert db.execute("SELECT printed_identifier FROM semantic_fields WHERE field_id='transaction-detail'").fetchone() == (None,)
        assert db.execute("SELECT field_id FROM semantic_child").fetchone() == ('existing-line',)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_initialize_makes_static_printed_identifier_nullable_and_preserves_rule_targets(tmp_path):
    database = tmp_path / "legacy-static-identifier.sqlite"
    schema = Path(__file__).parents[1].joinpath("cra_forms/schema.sql").read_text(encoding="utf-8")
    marker = "CREATE TABLE IF NOT EXISTS static_field_candidates ("
    start = schema.index(marker)
    end = schema.index("\n);", start) + 3
    legacy_table = schema[start:end].replace("printed_identifier TEXT,", "printed_identifier TEXT NOT NULL,")
    schema = schema[:start] + legacy_table + schema[end:]
    with sqlite3.connect(database) as db:
        db.executescript(schema)
        db.execute("INSERT INTO forms(form_id, family, role) VALUES ('T2203', 'T1', 'schedule')")
        db.execute(
            "INSERT INTO editions(edition_id, form_id, applicability) "
            "VALUES ('T2203-2025-printed', 'T2203', '2025')"
        )
        sha = "a" * 64
        db.execute(
            "INSERT INTO artifacts(sha256, edition_id, source_url, language, byte_size, media_type, "
            "has_xfa, page_count, field_count, widget_count) "
            "VALUES (?, 'T2203-2025-printed', 'https://example.test/form.pdf', 'en', 1, 'application/pdf', 0, 1, 0, 0)",
            (sha,),
        )
        db.execute(
            "INSERT INTO pages(sha256, page_index, width, height, rotation, text_content, text_status, "
            "media_x0, media_y0, media_x1, media_y1, crop_x0, crop_y0, crop_x1, crop_y1) "
            "VALUES (?, 0, 612, 792, 0, '', 'extracted', 0, 0, 612, 792, 0, 0, 612, 792)",
            (sha,),
        )
        db.execute(
            "INSERT INTO static_field_candidates(sha256, field_id, page_index, identifier_kind, "
            "printed_identifier, occurrence, value_type, description, x0, y0, x1, y1, label_x0, "
            "label_y0, label_x1, label_y1, coordinate_space, extraction_method, status) "
            "VALUES (?, 'child-name', 0, 'field_key', 'legacy', 0, 'text', 'Child name', "
            "1, 1, 20, 10, 1, 12, 20, 20, 'page', 'legacy-v1', 'geometry_candidate_review_required')",
            (sha,),
        )
        db.execute(
            "INSERT INTO rules(rule_id, form_id, edition_id, rule_kind, logic_status, extraction_method) "
            "VALUES ('legacy-rule', 'T2203', 'T2203-2025-printed', 'transfer', 'written_only', 'legacy-v1')"
        )
        db.execute(
            "INSERT INTO rule_static_field_targets(rule_id, sha256, field_id, relationship) "
            "VALUES ('legacy-rule', ?, 'child-name', 'input')", (sha,),
        )
        db.commit()

        _initialize(db)

        columns = {row[1]: row for row in db.execute("PRAGMA table_info(static_field_candidates)")}
        assert columns["printed_identifier"][3] == 0
        db.execute(
            "INSERT INTO static_field_candidates(sha256, field_id, page_index, identifier_kind, "
            "printed_identifier, occurrence, value_type, description, x0, y0, x1, y1, label_x0, "
            "label_y0, label_x1, label_y1, coordinate_space, extraction_method, status) "
            "VALUES (?, 'child-relationship', 0, 'field_key', NULL, 0, 'text', 'Relationship', "
            "21, 1, 40, 10, 21, 12, 40, 20, 'page', 'new-v1', 'geometry_candidate_review_required')",
            (sha,),
        )
        assert db.execute(
            "SELECT printed_identifier FROM static_field_candidates WHERE field_id='child-relationship'"
        ).fetchone() == (None,)
        assert db.execute(
            "SELECT relationship FROM rule_static_field_targets WHERE field_id='child-name'"
        ).fetchone() == ("input",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_initialize_removes_unique_xfa_binding_path_constraint_and_preserves_rows(tmp_path):
    database = tmp_path / "legacy.sqlite"
    with sqlite3.connect(database) as db:
        db.executescript("""
            CREATE TABLE semantic_fields(field_id TEXT PRIMARY KEY);
            CREATE TABLE artifacts(sha256 TEXT PRIMARY KEY);
            CREATE TABLE xfa_fields(
                sha256 TEXT NOT NULL,
                template_path TEXT NOT NULL,
                PRIMARY KEY(sha256, template_path)
            );
            CREATE TABLE field_bindings(
                field_id TEXT NOT NULL REFERENCES semantic_fields(field_id),
                sha256 TEXT NOT NULL REFERENCES artifacts(sha256),
                template_path TEXT NOT NULL,
                dataset_path_candidate TEXT,
                dataset_match_status TEXT NOT NULL,
                pdf_field_name_candidate TEXT,
                pdf_match_status TEXT NOT NULL,
                binding_status TEXT NOT NULL,
                PRIMARY KEY(field_id, sha256),
                UNIQUE(sha256, template_path),
                FOREIGN KEY(sha256, template_path) REFERENCES xfa_fields(sha256, template_path)
            );
            PRAGMA foreign_keys=OFF;
            INSERT INTO semantic_fields VALUES ('legacy-field');
            INSERT INTO artifacts VALUES ('legacy-sha');
            INSERT INTO xfa_fields VALUES ('legacy-sha', 'form.Page.Cell');
            INSERT INTO field_bindings VALUES (
                'legacy-field', 'legacy-sha', 'form.Page.Cell', NULL,
                'acroform_only_exact_path', 'pdf-field', 'unique_exact_path',
                'candidate_acroform_only'
            );
        """)
        _initialize(db)
        row = db.execute(
            "SELECT field_id, sha256, template_path, pdf_field_name_candidate "
            "FROM field_bindings"
        ).fetchone()
        assert row == ('legacy-field', 'legacy-sha', 'form.Page.Cell', 'pdf-field')
        unique_indexes = [
            index[1] for index in db.execute("PRAGMA index_list(field_bindings)")
            if index[2] and any(
                column[2] == 'template_path'
                for column in db.execute(f"PRAGMA index_info('{index[1]}')")
            )
        ]
        assert unique_indexes == []
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_initialize_allows_rule_targets_for_repeated_semantic_fields(tmp_path):
    database = tmp_path / "legacy-rule-targets.sqlite"
    schema = Path(__file__).parents[1].joinpath("cra_forms/schema.sql").read_text(encoding="utf-8")
    schema = schema.replace(
        "PRIMARY KEY(rule_id, target_sha256, target_template_path, field_id)",
        "PRIMARY KEY(rule_id, target_sha256, target_template_path)",
    )
    with sqlite3.connect(database) as db:
        db.executescript(schema)
        db.execute("INSERT INTO forms(form_id,family,role) VALUES ('T2SCH4','T2','schedule')")
        db.execute("INSERT INTO editions(edition_id,form_id,applicability) VALUES ('ed','T2SCH4','2025')")
        db.execute(
            "INSERT INTO artifacts(sha256,edition_id,source_url,language,byte_size,media_type,"
            "has_xfa,page_count,field_count,widget_count) "
            "VALUES ('sha','ed','https://example.test/form.pdf','fr',1,'application/pdf',1,1,0,0)"
        )
        db.execute(
            "INSERT INTO xfa_fields(sha256,template_path,field_name) VALUES ('sha','path','field')"
        )
        for occurrence in (0, 1):
            db.execute(
                "INSERT INTO semantic_fields(field_id,form_id,edition_id,identifier_kind,"
                "printed_identifier,occurrence,value_type,normalization_status,method_version) "
                "VALUES (?, 'T2SCH4','ed','amount_code','4B',?,'decimal','candidate','test')",
                (f"field-{occurrence}", occurrence),
            )
        db.execute("INSERT INTO rules VALUES ('rule','T2SCH4','ed','written_only','written_only','test')")
        db.execute(
            "INSERT INTO rule_field_targets VALUES ('rule','field-0','sha','path','amount_code','4B','applies_to_field')"
        )
        _initialize(db)
        db.execute(
            "INSERT INTO rule_field_targets VALUES ('rule','field-1','sha','path','amount_code','4B','applies_to_field')"
        )
        assert db.execute(
            "SELECT field_id FROM rule_field_targets ORDER BY field_id"
        ).fetchall() == [('field-0',), ('field-1',)]
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
