import hashlib
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

from cra_forms.geometry_ingest import promote_intake_xfa_geometry


ROOT = Path(__file__).resolve().parents[1]


def _create_intake_db(path, digest):
    with sqlite3.connect(path) as db:
        db.executescript("""
            CREATE TABLE intake_documents(sha256 TEXT PRIMARY KEY, has_xfa INTEGER);
            CREATE TABLE intake_xfa_fields(
                sha256 TEXT, field_index INTEGER, template_path TEXT,
                input_type TEXT, accessible_label TEXT
            );
            CREATE TABLE intake_field_candidates(
                sha256 TEXT, candidate_id TEXT, source_kind TEXT, source_index INTEGER
            );
            CREATE TABLE intake_xfa_rendered_geometry(
                sha256 TEXT, candidate_id TEXT, renderer TEXT, renderer_version TEXT,
                page_index INTEGER, x0 REAL, y0 REAL, x1 REAL, y1 REAL,
                page_width_points REAL, page_height_points REAL, coordinate_space TEXT,
                css_pixels_per_pdf_point REAL, pdfjs_field_id TEXT, source_label TEXT,
                input_pdf_sha256 TEXT, extraction_method TEXT, review_status TEXT,
                evidence_json TEXT
            );
        """)
        db.execute("INSERT INTO intake_documents VALUES (?,1)", (digest,))
        rows = [
            (0, "unique.path", "text", "Unique label"),
            (1, "ambiguous.path", "text", "Repeated label"),
            (2, "ambiguous.path", "text", "Repeated label"),
        ]
        for index, path_value, value_type, label in rows:
            candidate_id = f"xfa:{index}"
            db.execute("INSERT INTO intake_xfa_fields VALUES (?,?,?,?,?)",
                       (digest, index, path_value, value_type, label))
            db.execute("INSERT INTO intake_field_candidates VALUES (?,?,?,?)",
                       (digest, candidate_id, "xfa", index))
            db.execute("INSERT INTO intake_xfa_rendered_geometry VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (digest, candidate_id, "Mozilla PDF.js", "5.4.624", index,
                        10.0, 20.0, 110.0, 40.0, 612.0, 792.0,
                        "xfa_page_top_left_pdf_points", 1.0, f"field{index}", label,
                        digest, "pdfjs-xfa-control-discovery-dom-bbox-v1", "review_required", "{}"))


def _create_catalog_db(path, digest):
    with sqlite3.connect(path) as db:
        db.executescript("""
            CREATE TABLE artifacts(sha256 TEXT PRIMARY KEY, has_xfa INTEGER);
            CREATE TABLE xfa_field_instances(
                sha256 TEXT, template_path TEXT, instance_index INTEGER,
                input_type TEXT, accessible_label TEXT
            );
            CREATE TABLE xfa_rendered_geometry(
                sha256 TEXT, template_path TEXT, instance_index INTEGER,
                renderer TEXT, renderer_version TEXT, page_index INTEGER,
                x0 REAL, y0 REAL, x1 REAL, y1 REAL, page_width_points REAL,
                page_height_points REAL, coordinate_space TEXT,
                css_pixels_per_pdf_point REAL, pdfjs_field_id TEXT,
                source_label TEXT, input_pdf_sha256 TEXT, extraction_method TEXT,
                evidence_json TEXT,
                PRIMARY KEY(sha256,template_path,instance_index,renderer,renderer_version)
            );
        """)
        db.execute("INSERT INTO artifacts VALUES (?,1)", (digest,))
        db.execute("INSERT INTO xfa_field_instances VALUES (?,?,?,?,?)",
                   (digest, "unique.path", 0, "text", "Unique label"))
        db.executemany("INSERT INTO xfa_field_instances VALUES (?,?,?,?,?)", [
            (digest, "ambiguous.path", 0, "text", "Repeated label"),
            (digest, "ambiguous.path", 1, "text", "Repeated label"),
        ])


def test_promote_intake_geometry_maps_only_unique_catalog_xfa_identity(tmp_path):
    digest = hashlib.sha256(b"blank xfa test pdf").hexdigest()
    intake = tmp_path / "intake.sqlite"
    catalog = tmp_path / "catalog.sqlite"
    _create_intake_db(intake, digest)
    _create_catalog_db(catalog, digest)
    wrong_digest = hashlib.sha256(b"different PDF").hexdigest()
    with sqlite3.connect(intake) as db:
        db.execute(
            "UPDATE intake_xfa_rendered_geometry SET input_pdf_sha256=? "
            "WHERE sha256=? AND candidate_id='xfa:2'", (wrong_digest, digest),
        )

    command = subprocess.run(
        [sys.executable, "-m", "cra_forms", "promote-intake-xfa-geometry",
         "--intake-database", str(intake), "--catalog-database", str(catalog),
         "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert command.returncode == 0, command.stderr
    result = json.loads(command.stdout)

    assert result["promoted_geometry_count"] == 1
    assert result["unresolved_geometry_count"] == 2
    assert {item["reason"] for item in result["unresolved_geometry"]} == {
        "catalog_xfa_identity_not_unique", "source_hash_mismatch",
    }
    with sqlite3.connect(catalog) as db:
        rows = db.execute(
            "SELECT template_path,instance_index,x0,y0,x1,y1,extraction_method,evidence_json "
            "FROM xfa_rendered_geometry",
        ).fetchall()
    assert len(rows) == 1
    assert rows[0][:6] == ("unique.path", 0, 10.0, 20.0, 110.0, 40.0)
    assert rows[0][6] == "pdfjs-xfa-discovery-promoted-v1"
    assert '"semantic_mapping_status": "review_required"' in rows[0][7]

    repeated = promote_intake_xfa_geometry(intake, catalog, digest)
    assert repeated["promoted_geometry_count"] == 1
    with sqlite3.connect(catalog) as db:
        assert db.execute("SELECT count(*) FROM xfa_rendered_geometry").fetchone()[0] == 1
