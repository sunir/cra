import json
import hashlib
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from pypdf import PdfReader
from reportlab.pdfgen import canvas

from cra_forms import harvest_index as module
from cra_forms import __main__ as cli
from cra_forms.discover import landing_page_purpose_candidate
from cra_forms.generic_intake import (
    SIGNATURE_POLICY_VERSION, _intake_tool_versions, describe_intake,
)
from cra_forms.intake_coverage import intake_coverage_report
from cra_forms.ingest import _pdf_purpose_candidate
from cra_forms.schema_validation import validate_contract


ROOT = Path(__file__).parents[1]


def _write_fixture_pdf(path, *, text=(), rectangles=(), widgets=()):
    """Write deterministic, simple text/vector/form fixtures without PyMuPDF."""
    page_width, page_height = 612, 792
    document = canvas.Canvas(str(path), pagesize=(page_width, page_height), invariant=1)
    document.setFont("Helvetica", 11)
    for x, top_baseline, value in text:
        text_object = document.beginText(x, page_height - top_baseline)
        for line in value.splitlines():
            text_object.textLine(line)
        document.drawText(text_object)
    for x0, top, x1, bottom in rectangles:
        document.setLineWidth(0.5)
        document.rect(x0, page_height - bottom, x1 - x0, bottom - top, stroke=1, fill=0)
    for name, tooltip, (x0, top, x1, bottom) in widgets:
        document.acroForm.textfield(
            name=name, tooltip=tooltip,
            x=x0, y=page_height - bottom, width=x1 - x0, height=bottom - top, value="",
        )
    document.save()


def test_harvest_retries_transient_sqlite_lock_failures(monkeypatch):
    attempts = 0
    delays = []

    def run_one():
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            return {"status": "discovery_failed", "error": "OperationalError: database is locked"}
        return {"status": "intake_complete"}

    monkeypatch.setattr(module.time, "sleep", delays.append)
    result = module._retry_transient_database_locks(run_one)

    assert result == {"status": "intake_complete"}
    assert attempts == 3
    assert delays == [0.25, 0.5]


def test_harvest_does_not_retry_non_lock_failures(monkeypatch):
    attempts = 0

    def run_one():
        nonlocal attempts
        attempts += 1
        return {"status": "discovery_failed", "error": "ValueError: invalid PDF"}

    monkeypatch.setattr(module.time, "sleep", pytest.fail)
    result = module._retry_transient_database_locks(run_one)

    assert result["status"] == "discovery_failed"
    assert attempts == 1


@pytest.mark.parametrize(("url", "expected"), [
    ("https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/5000-r.html", "5000-R"),
    ("https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2.html", "T2"),
    ("https://www.canada.ca/fr/agence-revenu/services/formulaires-publications/formulaires/t2sch1.html", "T2SCH1"),
    ("https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/rc151.html", "RC151"),
    ("https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/93-098.html", "93-098"),
    ("https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/agr-1.html", "AGR-1"),
    ("https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/agr-1-legal.html", "AGR-1-LEGAL"),
    ("https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/agr-1sum.html", "AGR-1SUM"),
    ("https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/aut-01.html", "AUT-01"),
    ("https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/aut-01x.html", "AUT-01X"),
    ("https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/dst-t183.html", "DST-T183"),
    ("https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/uht-183.html", "UHT-183"),
    ("https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/uht-2900.html", "UHT-2900"),
    ("https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/tax-information.html", None),
    ("https://www.canada.ca/en/revenue-agency/services/forms-publications/tax-packages-years/general-income-tax-benefit-package.html", None),
    ("https://example.com/forms/5000-r.html", None),
])
def test_page_form_id_candidate_uses_only_official_form_like_slugs(url, expected):
    assert module.page_form_id_candidate(url) == expected


def test_page_form_id_candidates_cover_the_pinned_bilingual_cra_index_exactly():
    inventory = json.loads(
        (ROOT / "specs/evidence/discovery-cra-form-index.json").read_text(
            encoding="utf-8"
        )
    )
    entries = inventory["entries"]
    assert len(entries) == 1265

    checked = 0
    for entry in entries:
        expected = entry["form_id"]
        for language in ("en", "fr"):
            landing_url = entry["languages"][language]["landing_url"]
            assert module.page_form_id_candidate(landing_url) == expected, (
                expected, language, landing_url
            )
            checked += 1

    assert checked == 2530


@pytest.mark.parametrize(("boilerplate", "purpose"), [
    (
        [
            "You must download the accessible fillable PDF to your computer.",
            "Use your preferred screen reader to listen to the e-text file.",
            "You can order forms and publications in digital audio, electronic text, braille, or large print.",
            "You can order digital audio, electronic text, braille or large print versions.",
        ],
        "Use this form to request an adjustment to an individual income tax return.",
    ),
    (
        [
            "Vous devez télécharger le formulaire PDF à remplir.",
            "Utilisez votre lecteur d’écran préféré pour écouter le fichier en format électronique.",
            "Utilisez le lecteur d'écran de votre choix pour écouter le fichier texte électronique.",
            "Vous pouvez commander des formulaires et des publications en fichier audio numérique, en texte électronique, en braille ou en gros caractères afin qu'ils vous soient envoyés par la poste :",
            "Vous pouvez commander des versions audio, électroniques, en braille ou en gros caractères.",
        ],
        "Utilisez ce formulaire pour demander un redressement d’une déclaration de revenus.",
    ),
], ids=("en", "fr"))
def test_landing_page_purpose_skips_download_and_accessibility_boilerplate(
    boilerplate, purpose,
):
    assert landing_page_purpose_candidate(None, boilerplate) is None
    assert landing_page_purpose_candidate(None, [*boilerplate, purpose]) == purpose
    assert landing_page_purpose_candidate(boilerplate[1], [purpose]) == purpose


def test_harvest_schema_migrates_page_form_id_candidate_columns(tmp_path):
    database = tmp_path / "legacy.sqlite"
    with sqlite3.connect(database) as db:
        db.execute("""CREATE TABLE intake_discoveries (
            form_id TEXT NOT NULL, language TEXT NOT NULL, title TEXT NOT NULL,
            landing_url TEXT NOT NULL, candidate_urls TEXT NOT NULL,
            status TEXT NOT NULL, error TEXT, PRIMARY KEY(form_id, language))""")
        db.execute(
            "INSERT INTO intake_discoveries VALUES(?,?,?,?,?,?,?)",
            ("CRA-PAGE-old", "en", "Old form", "https://www.canada.ca/en/forms/rc151.html",
             "[]", "intake_complete", None),
        )
        module._ensure_harvest_schema(db)
        columns = {row[1] for row in db.execute("PRAGMA table_info(intake_discoveries)")}
        assert {"page_form_id_candidate", "page_form_id_method"}.issubset(columns)
        assert db.execute(
            "SELECT title,page_form_id_candidate,page_form_id_method FROM intake_discoveries"
        ).fetchone() == ("Old form", "RC151", "cra_landing_url_slug_v2")


def test_harvest_schema_upgrades_existing_url_candidate_method(tmp_path):
    database = tmp_path / "v1-url-candidate.sqlite"
    with sqlite3.connect(database) as db:
        db.execute("""CREATE TABLE intake_discoveries (
            form_id TEXT NOT NULL, language TEXT NOT NULL, title TEXT NOT NULL,
            landing_url TEXT NOT NULL, candidate_urls TEXT NOT NULL,
            page_form_id_candidate TEXT, page_form_id_method TEXT,
            status TEXT NOT NULL, error TEXT,
            PRIMARY KEY(form_id, language))""")
        db.execute(
            "INSERT INTO intake_discoveries VALUES(?,?,?,?,?,?,?,?,?)",
            ("AGR-1", "en", "Old form", "https://www.canada.ca/en/forms/agr-1.html",
             "[]", None, "cra_landing_url_slug_v1", "intake_complete", None),
        )
        module._ensure_harvest_schema(db)
        assert db.execute(
            "SELECT page_form_id_candidate,page_form_id_method FROM intake_discoveries"
        ).fetchone() == ("AGR-1", "cra_landing_url_slug_v2")


def test_purpose_source_map_hash_pins_official_bilingual_source(tmp_path):
    artifact = tmp_path / "guide.html"
    content = b'''<html><head><meta name="description" content="Use this form to report FHSA activities." /></head>
      <body><h1>Reporting FHSA activities</h1><p>Intro text.</p></body></html>'''
    artifact.write_bytes(content)
    digest = hashlib.sha256(content).hexdigest()
    source_map = tmp_path / "purpose-map.json"
    source_map.write_text(json.dumps({
        "schema_version": "1",
        "sources": [{
            "form_id": "t4fhsa", "language": "en",
            "source_url": "https://www.canada.ca/en/revenue-agency/reporting.html",
            "source_sha256": digest, "artifact_path": "guide.html",
        }],
    }), encoding="utf-8")

    loaded = module.load_purpose_source_map(source_map)
    evidence = loaded[("T4FHSA", "en")]
    assert evidence["source_sha256"] == digest
    assert evidence["source_title"] == "Reporting FHSA activities"
    assert evidence["purpose_candidate"] == "Use this form to report FHSA activities."
    assert evidence["extraction_method"] == "cra-supporting-page-purpose-v1"
    assert evidence["evidence_method"] == "meta_description"

    artifact.write_text("<html><body><p>Changed after pinning.</p></body></html>", encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        module.load_purpose_source_map(source_map)


def test_offline_replay_persists_purpose_source_when_reusing_current_pdf(tmp_path, monkeypatch):
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t4fhsa/source.json").read_text(encoding="utf-8")
    )
    inventory = json.loads(
        (ROOT / "specs/evidence/discovery-cra-form-index.json").read_text(encoding="utf-8")
    )
    artifact_dir = tmp_path / "artifacts"

    def copy_source(item, source_key, directory, suffix, expected_sha256):
        digest = item[source_key]
        if expected_sha256 is not None and expected_sha256 != digest:
            raise ValueError("pinned fixture hash mismatch")
        target = Path(directory) / f"{digest}{suffix}"
        target.parent.mkdir(parents=True, exist_ok=True)
        path_key = "landing_snapshot_path" if source_key == "landing_sha256" else "pdf_path"
        target.write_bytes((ROOT / item[path_key]).read_bytes())
        return target, digest

    def fetch_landing(url, directory, expected_sha256=None):
        language = "fr" if "/fr/" in url else "en"
        item = source["languages"][language]
        assert url == item["landing_url"]
        return copy_source(item, "landing_sha256", directory, ".html", expected_sha256)

    def fetch_pdf(url, directory, expected_sha256=None):
        item = next(item for item in source["languages"].values() if item["pdf_url"] == url)
        return copy_source(item, "pdf_sha256", directory, ".pdf", expected_sha256)

    monkeypatch.setattr(module, "fetch_html", fetch_landing)
    monkeypatch.setattr(module, "fetch_pdf", fetch_pdf)

    database = tmp_path / "intake.sqlite"
    initial = module.harvest_index_pdfs(
        inventory, database, artifact_dir, form_ids={"T4FHSA"}, offline=False,
    )
    assert initial["status_counts"] == {"intake_complete": 2}
    with sqlite3.connect(database) as db:
        db.execute(
            "UPDATE intake_discoveries SET landing_evidence_version='cra-landing-evidence-v6', "
            "page_form_id_candidate=NULL,page_form_id_method=NULL WHERE form_id='T4FHSA'"
        )

    purpose_sources = module.load_purpose_source_map(
        ROOT / "specs/evidence/cra-purpose-source-map.json"
    )
    replay = module.harvest_index_pdfs(
        inventory, database, artifact_dir, form_ids={"T4FHSA"},
        purpose_sources=purpose_sources, offline=True,
    )
    assert replay["status_counts"] == {"intake_complete": 2}
    assert all(row["intake"]["reused_existing_intake"] for row in replay["results"])
    by_language = {row["language"]: row for row in replay["results"]}
    with sqlite3.connect(database) as db:
        saved = db.execute(
            "SELECT language,source_url,source_sha256,purpose_candidate,review_status "
            "FROM intake_document_purpose_sources WHERE form_id='T4FHSA' ORDER BY language"
        ).fetchall()
        identifier_candidates = db.execute(
            "SELECT language,page_form_id_candidate,page_form_id_method "
            "FROM intake_discoveries WHERE form_id='T4FHSA' ORDER BY language"
        ).fetchall()
        assert len(saved) == 2
        assert identifier_candidates == [
            ("en", "T4FHSA", "cra_landing_url_slug_v2"),
            ("fr", "T4FHSA", "cra_landing_url_slug_v2"),
        ]
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    for language, item in source["languages"].items():
        pdf_digest = item["pdf_sha256"]
        described = describe_intake(database, sha256=pdf_digest)["documents"][0]
        evidence = described["purpose_evidence_candidates"]
        assert len(evidence) == 1
        assert evidence[0]["source_role"] == "supporting_cra_source"
        assert evidence[0]["review_status"] == "review_required"
        assert by_language[language]["purpose_evidence_candidates"] == evidence
    assert [(row[0], row[4]) for row in saved] == [
        ("en", "review_required"), ("fr", "review_required"),
    ]


def test_first_page_usage_purpose_extracts_bilingual_t2_schedule525_instructions():
    source_root = Path(__file__).parents[1] / "data/sources/t2-indexed/T2SCH525"
    expected_fragments = {
        "en": ("Use this schedule if you are a corporation", "calculate an Ontario political contributions tax credit"),
        "fr": ("Utilisez cette annexe si vous êtes une société", "calculer un crédit d'impôt de l'Ontario pour contributions politiques"),
    }
    for language, fragments in expected_fragments.items():
        pdf = next((source_root / language).glob("*.pdf"))
        source_text = PdfReader(pdf, strict=True).pages[0].extract_text() or ""
        purpose = _pdf_purpose_candidate(source_text, language)
        assert purpose
        assert all(fragment.casefold() in purpose.casefold() for fragment in fragments)
        assert "file this schedule with" not in purpose.casefold()
        assert "produisez cette annexe avec" not in purpose.casefold()
    assert _pdf_purpose_candidate("Ordinary form body", "en") is None


def test_landing_rule_candidate_extraction_preserves_english_and_french_text():
    source_hash = "a" * 64
    english = module.extract_landing_rule_candidates(
        ["Use this form to report income.",
         "Complete this form if you received employment income."],
        "en", "https://www.canada.ca/en/cra/form.html", source_hash,
    )
    french = module.extract_landing_rule_candidates(
        ["Remplissez ce formulaire si vous avez reçu un revenu d'emploi."],
        "fr", "https://www.canada.ca/fr/arc/formulaire.html", source_hash,
    )
    assert len(english) == len(french) == 1
    assert english[0]["text"] == "Complete this form if you received employment income."
    assert french[0]["text"] == "Remplissez ce formulaire si vous avez reçu un revenu d'emploi."
    assert english[0]["kind_candidate"] == french[0]["kind_candidate"] == "eligibility_condition"
    assert english[0]["source_sha256"] == french[0]["source_sha256"] == source_hash
    assert all(item["review_status"] == "review_required" and item["logic_status"] == "text_only"
               for item in (english[0], french[0]))


def test_landing_rule_extraction_omits_reader_and_accessibility_boilerplate():
    source_hash = "b" * 64
    english = module.extract_landing_rule_candidates(
        ["You must download and open fillable PDFs in Acrobat Reader 10 or higher.",
         "Complete this form if you received employment income."],
        "en", "https://www.canada.ca/en/cra/form.html", source_hash,
    )
    french = module.extract_landing_rule_candidates(
        ["Vous devez télécharger et ouvrir le formulaire PDF à remplir dans Acrobat Reader 10 ou dans une version plus récente.",
         "Vous pouvez commander le formulaire en fichier audio numérique, en texte électronique, en braille et en gros caractères.",
         "Utilisez cette annexe pour calculer le montant à déclarer."],
        "fr", "https://www.canada.ca/fr/arc/formulaire.html", source_hash,
    )
    assert [item["text"] for item in english] == [
        "Complete this form if you received employment income.",
    ]
    assert [item["text"] for item in french] == [
        "Utilisez cette annexe pour calculer le montant à déclarer.",
    ]
    assert french[0]["kind_candidate"] == "calculation_instruction"


def test_landing_rule_refresh_replaces_rows_for_the_same_source_hash(tmp_path):
    database = tmp_path / "landing-rules.sqlite"
    digest = "c" * 64
    candidate = {
        "paragraph_index": 2, "candidate_id": "old", "text": "old directive",
        "kind_candidate": "form_instruction", "source_url": "https://www.canada.ca/en/cra/form.html",
        "extraction_method": module.LANDING_RULE_EXTRACTOR_VERSION,
        "review_status": "review_required", "logic_status": "text_only",
    }
    with sqlite3.connect(database) as db:
        module._ensure_harvest_schema(db)
        module._replace_landing_rule_candidates(db, "RC999", "en", digest, [candidate])
        module._replace_landing_rule_candidates(db, "RC999", "en", digest, [])
        assert db.execute(
            "SELECT count(*) FROM intake_landing_rule_candidates "
            "WHERE form_id='RC999' AND language='en' AND source_landing_sha256=?", (digest,),
        ).fetchone() == (0,)


def test_landing_evidence_is_retained_when_pdf_fetch_fails(tmp_path, monkeypatch):
    page = tmp_path / "landing.html"
    page.write_text('''<html><head><meta name="description" content="Report a benefit." /></head>
      <main><h1>RC999 Benefit Request</h1>
      <p>Complete this form if you meet the stated conditions.</p>
      <a href="https://www.canada.ca/content/dam/cra-arc/forms/rc999-fill.pdf">Fillable PDF</a>
      </main></html>''', encoding="utf-8")
    digest = hashlib.sha256(page.read_bytes()).hexdigest()
    monkeypatch.setattr(module, "fetch_html", lambda *_args, **_kwargs: (page, digest))

    def fail_pdf_fetch(*_args, **_kwargs):
        raise ValueError("source response is not a valid PDF")

    monkeypatch.setattr(module, "fetch_pdf", fail_pdf_fetch)
    database = tmp_path / "partial.sqlite"
    result = module.intake_cra_landing_page(
        "https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/rc999.html",
        "RC999", "en", database, tmp_path / "artifacts",
    )

    assert result["status"] == "discovery_failed"
    assert result["landing_sha256"] == digest
    with sqlite3.connect(database) as db:
        discovery = db.execute(
            "SELECT landing_page_heading_candidate,landing_page_purpose_candidate,status "
            "FROM intake_discoveries WHERE form_id='RC999' AND language='en'"
        ).fetchone()
        assert discovery == ("RC999 Benefit Request", "Report a benefit.", "discovery_failed")
        rule = db.execute(
            "SELECT text,source_landing_sha256,logic_status "
            "FROM intake_landing_rule_candidates WHERE form_id='RC999' AND language='en'"
        ).fetchone()
        assert rule == ("Complete this form if you meet the stated conditions.", digest, "text_only")


def test_intake_cra_page_uses_pdf_purpose_when_landing_has_only_accessibility_text(
    tmp_path, monkeypatch,
):
    landing = tmp_path / "aut-01.html"
    landing.write_text('''<html><main><h1>AUT-01 Authorize a Representative for Offline Access</h1>
      <p>You must download the accessible fillable PDF to your computer.</p>
      <p>Use your preferred screen reader to listen to the e-text file.</p>
      <p>You can order digital audio, electronic text, braille or large print versions.</p>
      <a href="https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/aut-01/aut-01-fill-25e.pdf">Fillable PDF</a>
      </main></html>''', encoding="utf-8")
    pdf = tmp_path / "aut-01-fill-25e.pdf"
    _write_fixture_pdf(pdf, text=[(
        40, 50,
        "Protected B when completed\nAuthorize a Representative\n"
        "Use this form to authorize a representative to communicate on your behalf "
        "\nwith the Canada Revenue Agency (CRA) using only offline access.",
    )])
    landing_hash = hashlib.sha256(landing.read_bytes()).hexdigest()
    pdf_hash = hashlib.sha256(pdf.read_bytes()).hexdigest()

    monkeypatch.setattr(module, "fetch_html", lambda *_args, **_kwargs: (landing, landing_hash))
    monkeypatch.setattr(module, "fetch_pdf", lambda *_args, **_kwargs: (pdf, pdf_hash))
    database = tmp_path / "intake.sqlite"
    landing_url = "https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/aut-01.html"
    pdf_url = "https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/aut-01/aut-01-fill-25e.pdf"
    result = module.intake_cra_landing_page(
        landing_url, "AUT-01", "en", database, tmp_path / "artifacts",
    )

    expected_purpose = (
        "Use this form to authorize a representative to communicate on your behalf "
        "with the Canada Revenue Agency (CRA) using only offline access."
    )
    assert result["status"] == "intake_complete"
    assert result["pdf_url"] == pdf_url
    assert result["landing_page_heading_candidate"] == "AUT-01 Authorize a Representative for Offline Access"
    assert result["landing_page_purpose_candidate"] == expected_purpose
    assert result["landing_page_purpose_method"] == "pdf-first-page-purpose-instruction-v1"
    assert "screen reader" not in result["landing_page_purpose_candidate"].casefold()
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT landing_page_purpose_candidate,landing_page_purpose_method "
            "FROM intake_discoveries WHERE form_id='AUT-01' AND language='en'"
        ).fetchone() == (expected_purpose, "pdf-first-page-purpose-instruction-v1")
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    described = describe_intake(database, sha256=pdf_hash)
    assert described["contract_version"] == "3"
    validate_contract(
        json.loads((ROOT / "cra_forms/schemas/generic-intake-result.schema.json").read_text()),
        described,
    )
    description = described["documents"][0]
    purpose_source = description["purpose_evidence_candidates"][0]
    assert purpose_source["source_role"] == "form_pdf"
    assert purpose_source["source_url"] == pdf_url
    assert purpose_source["source_sha256"] == pdf_hash
    assert purpose_source["purpose_candidate"] == expected_purpose


@pytest.mark.parametrize(("new_purpose", "new_method", "cached_purpose", "cached_method", "expected"), [
    (
        None, None, "Complete this form to request a benefit.",
        "pdf-xfa-template-purpose-instruction-v1",
        ("Complete this form to request a benefit.", "pdf-xfa-template-purpose-instruction-v1"),
    ),
    (
        "Use this form to report income.", "pdf-first-page-purpose-instruction-v1",
        "Complete this form to request a benefit.", "pdf-xfa-template-purpose-instruction-v1",
        ("Use this form to report income.", "pdf-first-page-purpose-instruction-v1"),
    ),
    (
        None, None, "Use this form to report income.", "pdf-first-page-purpose-bullet-v1",
        (None, None),
    ),
])
def test_landing_evidence_refresh_preserves_only_cached_xfa_purpose_fallback(
    new_purpose, new_method, cached_purpose, cached_method, expected,
):
    assert module._preserve_cached_xfa_purpose(
        new_purpose, new_method, cached_purpose, cached_method,
    ) == expected


def test_intake_cra_page_requires_language_when_url_has_no_localized_prefix(tmp_path):
    with pytest.raises(ValueError, match="language must be supplied"):
        module.intake_cra_landing_page(
            "https://www.canada.ca/revenue-agency/forms-publications/forms/t4e.html",
            "T4E", None, tmp_path / "intake.sqlite", tmp_path / "artifacts",
        )


def test_intake_cra_page_runs_public_manifest_free_landing_to_sqlite_pipeline(
    tmp_path, monkeypatch, capsys,
):
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    landing = tmp_path / "t4-landing.html"
    landing.write_text('''<html><head><meta name="description" content="Report employment income." /></head>
      <main><h1>T4 Statement of Remuneration Paid</h1>
      <p>Use this form to report employment income.</p>
      <p>This section provides general information item 1.</p>
      <p>This section provides general information item 2.</p>
      <p>This section provides general information item 3.</p>
      <p>This section provides general information item 4.</p>
      <p>This section provides general information item 5.</p>
      <p>This section provides general information item 6.</p>
      <p>This section provides general information item 7.</p>
      <p>This section provides general information item 8.</p>
      <p>This section provides general information item 9.</p>
      <p>This section provides general information item 10.</p>
      <p>This section provides general information item 11.</p>
      <p>Complete this form if you received employment income from an employer.</p>
      <a href="https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t4/t4-fill-26e.pdf">Fillable PDF</a>
      <a href="https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t4/t4-fill-26e-copy.pdf">Fillable PDF alternate</a>
      </main></html>''', encoding="utf-8")
    pdf = tmp_path / "t4-fill-26e.pdf"
    _write_fixture_pdf(
        pdf, text=[(40, 50, "T4 Statement of Remuneration Paid")],
        widgets=[("employee_name", "Employee name", (40, 100, 240, 122))],
    )

    landing_hash = hashlib.sha256(landing.read_bytes()).hexdigest()
    pdf_hash = hashlib.sha256(pdf.read_bytes()).hexdigest()
    database = tmp_path / "generic.sqlite"
    artifact_dir = tmp_path / "artifacts"
    def cache_artifact(source: Path, cache_dir: Path, digest: str, suffix: str):
        destination = cache_dir / f"{digest}{suffix}"
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(source.read_bytes())
        return destination, digest

    monkeypatch.setattr(module, "fetch_html", lambda _url, directory, *_args, **_kwargs:
                        cache_artifact(landing, Path(directory), landing_hash, ".html"))
    monkeypatch.setattr(module, "fetch_pdf", lambda _url, directory, *_args, **_kwargs:
                        cache_artifact(pdf, Path(directory), pdf_hash, ".pdf"))
    arguments = [
        "cra-forms", "intake-cra-page", "--url",
        "https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t4.html",
        "--language", "en",
        "--source-url", "https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t4/t4-fill-26e.pdf",
        "--database", str(database), "--artifact-dir", str(artifact_dir),
    ]
    monkeypatch.setattr(sys, "argv", arguments)

    cli.main()
    result = json.loads(capsys.readouterr().out)
    assert result["operation"] == "intake_cra_page"
    assert result["form_id"].startswith("CRA-PAGE-")
    assert result["identity_method"] == "url_sha256_prefix"
    assert result["status"] == "intake_complete"
    assert result["landing_sha256"] == landing_hash
    assert result["pdf_url"].endswith("t4-fill-26e.pdf")
    assert len(result["candidate_urls"]) == 2
    assert result["intake"]["sha256"] == pdf_hash
    result_schema = json.loads(
        (Path(__file__).parents[1] / "cra_forms/schemas/cra-page-intake-result.schema.json").read_text()
    )
    Draft202012Validator.check_schema(result_schema)
    Draft202012Validator(result_schema).validate(result)

    description = describe_intake(database, sha256=pdf_hash)
    schema = json.loads((Path(__file__).parents[1] / "cra_forms/schemas/generic-intake-result.schema.json").read_text())
    Draft202012Validator(schema).validate(description)
    document = description["documents"][0]
    assert document["identity"]["source_form_id"] == result["form_id"]
    assert document["identity"]["source_title"] == "T4 Statement of Remuneration Paid"
    assert document["identity"]["source_language"] == "en"
    assert document["landing_evidence"][0]["purpose_candidate"] == "Report employment income."
    rule_candidate = document["landing_evidence"][0]["rule_candidates"][0]
    assert rule_candidate["paragraph_index"] == 12
    assert rule_candidate["kind_candidate"] == "eligibility_condition"
    assert rule_candidate["text"] == "Complete this form if you received employment income from an employer."
    assert rule_candidate["source_landing_sha256"] == landing_hash
    assert rule_candidate["logic_status"] == "text_only"
    assert document["field_candidates"][0]["localization"]["description_candidate"] == "Employee name"
    candidate_id = document["field_candidates"][0]["candidate_id"]

    def invoke_cli(arguments: list[str]) -> dict:
        monkeypatch.setattr(sys, "argv", ["cra-forms", *arguments])
        cli.main()
        return json.loads(capsys.readouterr().out)

    blank_read = invoke_cli([
        "read-intake", "--pdf", str(pdf), "--database", str(database),
        "--template-sha256", pdf_hash,
    ])
    assert next(field for field in blank_read["fields"] if field["candidate_id"] == candidate_id)["value_status"] == "blank"
    request_path = tmp_path / "fill-request.json"
    request_path.write_text(json.dumps({
        "schema_version": "1", "template_sha256": pdf_hash,
        "values": {candidate_id: "Riley Example"},
    }), encoding="utf-8")
    filled_pdf = tmp_path / "t4-completed.pdf"
    fill_result = invoke_cli([
        "fill-intake", "--pdf", str(pdf), "--database", str(database),
        "--request", str(request_path), "--output", str(filled_pdf),
    ])
    assert fill_result["written"][0]["candidate_id"] == candidate_id
    assert fill_result["written"][0]["readback_value"] == "Riley Example"
    populated_read = invoke_cli([
        "read-intake", "--pdf", str(filled_pdf), "--database", str(database),
        "--template-sha256", pdf_hash,
    ])
    assert next(field for field in populated_read["fields"] if field["candidate_id"] == candidate_id)["value"] == "Riley Example"
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT discovery_method FROM intake_document_sources WHERE sha256=?", (pdf_hash,),
        ).fetchone() == ("direct_landing_page",)

    def unexpected_network(*_args, **_kwargs):
        pytest.fail("offline single-page intake must not access the network")

    monkeypatch.setattr(module, "fetch_html", unexpected_network)
    monkeypatch.setattr(module, "fetch_pdf", unexpected_network)
    replay = invoke_cli([*arguments[1:], "--offline"])
    Draft202012Validator(result_schema).validate(replay)
    assert replay["status"] == "intake_complete"
    assert replay["landing_sha256"] == landing_hash
    assert replay["intake"]["reused_existing_intake"] is True
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT count(*) FROM intake_documents").fetchone() == (1,)
        assert db.execute("SELECT count(*) FROM intake_discoveries").fetchone() == (1,)
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize((
    "language", "manifest_path", "pdf_path", "form_id", "candidate_id", "fill_value",
    "landing_title", "field_description", "rule_text_fragment",
), [
    ("en", "data/sources/t1-national/5000-r-fill-25e.manifest.json",
     "data/sources/t1-national/5000-r-fill-25e.pdf", None, "xfa:00001", "Casey",
     "5000-R Income Tax and Benefit Return (for select provinces and territories, depending on the tax year)",
     "Identification. First name.", "If this return is for a deceased person"),
    ("fr", "data/sources/t1-national/5000-r-fill-25f.manifest.json",
     "data/sources/t1-national/5000-r-fill-25f.pdf", None, "xfa:00001", "Casey",
     "5000-R Déclaration de revenus et de prestations (pour les provinces et territoires visés, selon l'année d'imposition)",
     "Identification. Prénom.", "Si cette déclaration concerne une personne décédée"),
    ("en", "data/sources/t2/t2-fill-26e.manifest.json",
     "data/sources/t2/t2-fill-26e.pdf", "T2", "xfa:00004", "Casey Example Ltd.",
     "T2 Corporation Income Tax Return", "Line 002. Corporation's name line 1.",
     "If yes, complete lines 011 to 018."),
    ("fr", "data/sources/t2/t2-fill-26f.manifest.json",
     "data/sources/t2/t2-fill-26f.pdf", None, "xfa:00004", "Casey Example Ltée",
     "T2 Déclaration de revenus des sociétés", "Ligne 002. Nom de la société. Rangée 1.",
     "Si oui, remplissez les lignes 011 à 018."),
])
def test_pinned_bilingual_t1_t2_landing_page_intake_fills_and_reads_real_pdf(
    language, manifest_path, pdf_path, form_id, candidate_id, fill_value, landing_title,
    field_description, rule_text_fragment, tmp_path, monkeypatch, capsys,
):
    """Exercise landing-page discovery through field I/O on a pinned return PDF."""
    def validate_schema(name: str, payload: dict) -> None:
        schema = json.loads((ROOT / "cra_forms/schemas" / name).read_text(encoding="utf-8"))
        validate_contract(schema, payload)

    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    manifest = json.loads((ROOT / manifest_path).read_text(encoding="utf-8"))
    source = next(
        item for item in manifest["localization_sources"]
        if item["metadata_key"] == "purpose"
    )
    landing = ROOT / source["artifact_path"]
    pdf = ROOT / pdf_path
    landing_hash = hashlib.sha256(landing.read_bytes()).hexdigest()
    pdf_hash = hashlib.sha256(pdf.read_bytes()).hexdigest()
    assert landing_hash == source["source_sha256"]
    assert pdf_hash == manifest["sha256"]

    def cache_fixture(path: Path, directory: Path, suffix: str, expected: str):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        assert digest == expected
        cached = Path(directory) / f"{digest}{suffix}"
        cached.parent.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(path.read_bytes())
        return cached, digest

    monkeypatch.setattr(
        module, "fetch_html",
        lambda _url, directory, *_args, **_kwargs:
            cache_fixture(landing, Path(directory), ".html", landing_hash),
    )
    monkeypatch.setattr(
        module, "fetch_pdf",
        lambda url, directory, *_args, **_kwargs: (
            cache_fixture(pdf, Path(directory), ".pdf", pdf_hash)
            if url == manifest["source_url"]
            else pytest.fail(f"selected unexpected PDF URL: {url}")
        ),
    )

    database = tmp_path / "t1-intake.sqlite"
    artifact_dir = tmp_path / "artifacts"
    page_url = manifest["landing_url"]
    arguments = ["cra-forms", "intake-cra-page", "--url", page_url]
    if form_id is not None:
        arguments.extend(("--form-id", form_id))
    arguments.extend(("--database", str(database), "--artifact-dir", str(artifact_dir)))

    def invoke_cli(*args: str) -> dict:
        monkeypatch.setattr(sys, "argv", list(args))
        cli.main()
        return json.loads(capsys.readouterr().out)

    intake = invoke_cli(*arguments)
    validate_schema("cra-page-intake-result.schema.json", intake)
    assert intake["status"] == "intake_complete"
    page_id_candidate = intake["page_form_id_candidate"]
    assert page_id_candidate == {
        "value": manifest["form_id"],
        "method": "cra_landing_url_slug_v2",
        "review_status": "review_required",
        "source_url": page_url,
        "source_sha256": landing_hash,
    }
    assert intake["language"] == language
    assert intake["identity_method"] == (
        "provided_form_id" if form_id is not None else "url_sha256_prefix"
    )
    if form_id is None:
        assert intake["form_id"] == (
            "CRA-PAGE-" + hashlib.sha256(page_url.encode("utf-8")).hexdigest()[:16]
        )
    assert intake["landing_sha256"] == landing_hash
    assert intake["pdf_url"] == manifest["source_url"]
    assert intake["intake"]["sha256"] == pdf_hash

    description = invoke_cli(
        "cra-forms", "describe-intake", "--database", str(database),
        "--sha256", pdf_hash,
    )
    validate_schema("generic-intake-result.schema.json", description)
    document = description["documents"][0]
    assert document["identity"]["source_form_id"] == intake["form_id"]
    assert document["identity"]["source_title"] == landing_title
    assert document["identity"]["source_language"] == language
    assert document["landing_evidence"][0]["purpose_candidate"] == manifest["purpose"]
    assert document["landing_evidence"][0]["landing_sha256"] == landing_hash
    assert document["landing_evidence"][0]["page_form_id_candidate"] == page_id_candidate
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT page_form_id_candidate,page_form_id_method FROM intake_discoveries "
            "WHERE form_id=? AND language=?", (intake["form_id"], language),
        ).fetchone() == (manifest["form_id"], "cra_landing_url_slug_v2")
    rule = next(
        item for item in document["pdf_rule_candidates"]
        if item["language"] == language and rule_text_fragment in item["text"]
    )
    assert rule["review_status"] == "review_required"
    assert rule["logic_status"] == "text_only"
    assert rule["bbox"] and rule["source_spans"]
    assert all(span["page_index"] == rule["page_index"] and span["bbox"]
               for span in rule["source_spans"])
    candidate = next(field for field in document["field_candidates"]
                     if field["candidate_id"] == candidate_id)
    assert candidate["localization"]["description_candidate"] == field_description
    widget = candidate["widget_candidates"][0]
    assert widget["display_bbox"] and len(widget["display_bbox"]) == 4
    assert widget["display_bbox_coordinate_space"] == "crop_relative_top_left_rotated_pdf_points"

    request = tmp_path / "t1-fill.json"
    request_payload = {
        "schema_version": "1", "template_sha256": pdf_hash,
        "values": {candidate_id: fill_value},
    }
    validate_schema("generic-intake-fill-request.schema.json", request_payload)
    request.write_text(json.dumps(request_payload), encoding="utf-8")
    filled_pdf = tmp_path / "t1-filled.pdf"
    fill = invoke_cli(
        "cra-forms", "fill-intake", "--pdf", str(pdf),
        "--database", str(database), "--request", str(request),
        "--output", str(filled_pdf),
    )
    validate_schema("generic-intake-runtime-result.schema.json", fill)
    assert fill["written"][0]["readback_value"] == fill_value
    readback = invoke_cli(
        "cra-forms", "read-intake", "--pdf", str(filled_pdf),
        "--database", str(database), "--template-sha256", pdf_hash,
    )
    validate_schema("generic-intake-runtime-result.schema.json", readback)
    assert next(
        field for field in readback["fields"]
        if field["candidate_id"] == candidate_id
    )["value"] == fill_value
    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        field_name = candidate["native_pdf_field_candidates"][0]
        render_report_path = tmp_path / "pdfjs-render-report.json"
        rendered = subprocess.run(
            [
                shutil.which("npm") or "npm", "run", "--silent", "render-check", "--",
                "--baseline-pdf", str(pdf), "--pdf", str(filled_pdf),
                "--field-name", field_name, "--expected", fill_value,
                "--screenshot", str(tmp_path / "filled-field.png"),
            ],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True,
            check=False,
        )
        assert rendered.returncode == 0, rendered.stderr
        render_report = json.loads(rendered.stdout)
        render_report_path.write_text(
            json.dumps(render_report, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        assert render_report["renderer"] == "Mozilla PDF.js"
        assert render_report["template_sha256"] == pdf_hash
        assert render_report["value"] == fill_value
        assert render_report["visible"] is True
        assert render_report["appearance_status"] == "visible_value_matched"
        assert (tmp_path / "filled-field.png").stat().st_size > 0

    def unexpected_network(*_args, **_kwargs):
        pytest.fail("offline T1 landing-page replay attempted network access")

    monkeypatch.setattr(module, "fetch_html", unexpected_network)
    monkeypatch.setattr(module, "fetch_pdf", unexpected_network)
    replay = invoke_cli(*arguments, "--offline")
    validate_schema("cra-page-intake-result.schema.json", replay)
    assert replay["status"] == "intake_complete"
    assert replay["landing_sha256"] == landing_hash
    assert replay["intake"]["sha256"] == pdf_hash
    assert replay["intake"]["reused_existing_intake"] is True
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT count(*) FROM intake_documents").fetchone() == (1,)
        assert db.execute("SELECT count(*) FROM intake_discoveries").fetchone() == (1,)
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_t4e_cra_page_auto_selects_pdf_and_replays_offline(
    tmp_path, monkeypatch, capsys, language,
):
    """Direct page intake auto-selects and replays the pinned T4E PDF bilingually."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    root = Path(__file__).parents[1]
    source = json.loads(
        (root / "data/sources/t1-inputs/t4e/source.json").read_text(encoding="utf-8")
    )
    localized = source["languages"][language]
    landing_path = root / localized["landing_snapshot_path"]
    pdf_path = root / localized["pdf_path"]
    landing_hash = hashlib.sha256(landing_path.read_bytes()).hexdigest()
    pdf_hash = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
    assert landing_hash == localized["landing_sha256"]
    assert pdf_hash == localized["pdf_sha256"]

    def cached_fixture(source_path: Path, cache_dir: Path, digest: str, suffix: str):
        assert hashlib.sha256(source_path.read_bytes()).hexdigest() == digest
        destination = cache_dir / f"{digest}{suffix}"
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(source_path.read_bytes())
        return destination, digest

    monkeypatch.setattr(
        module, "fetch_html",
        lambda _url, directory, **_kwargs: cached_fixture(
            landing_path, Path(directory), landing_hash, ".html",
        ),
    )

    def fetch_pdf(url, directory, **_kwargs):
        assert url == localized["pdf_url"]
        return cached_fixture(pdf_path, Path(directory), pdf_hash, ".pdf")

    monkeypatch.setattr(module, "fetch_pdf", fetch_pdf)
    database = tmp_path / f"t4e-page-{language}.sqlite"
    artifact_dir = tmp_path / f"t4e-artifacts-{language}"
    arguments = [
        "cra-forms", "intake-cra-page", "--url", localized["landing_url"],
        "--form-id", "T4E",
        "--database", str(database), "--artifact-dir", str(artifact_dir),
    ]

    def invoke(argv: list[str]) -> dict:
        monkeypatch.setattr(sys, "argv", argv)
        cli.main()
        return json.loads(capsys.readouterr().out)

    result_schema = json.loads(
        (root / "cra_forms/schemas/cra-page-intake-result.schema.json").read_text()
    )
    acquired = invoke(arguments)
    Draft202012Validator.check_schema(result_schema)
    Draft202012Validator(result_schema).validate(acquired)
    assert acquired["status"] == "intake_complete"
    assert acquired["form_id"] == "T4E"
    assert acquired["landing_sha256"] == landing_hash
    assert acquired["pdf_url"] == localized["pdf_url"]
    assert localized["pdf_url"] in acquired["candidate_urls"]
    assert acquired["intake"]["sha256"] == pdf_hash
    description = describe_intake(database, sha256=pdf_hash)["documents"][0]
    assert description["identity"]["source_title"] == localized["landing_title_candidate"]
    assert description["identity"]["source_language"] == language
    assert description["landing_evidence"][0]["purpose_candidate"] == localized["purpose_candidate"]
    assert len(description["field_candidates"]) == 59
    assert any(
        field["source_ref"] == "form1.Page1.Slip1.Box14.Slip1Box14"
        and field["printed_identifier"] == "14"
        and field["widget_candidates"][0]["display_bbox"]
        for field in description["field_candidates"]
    )
    request_path = root / f"specs/examples/t4e-generic-fill.{language}.json"
    request = json.loads(request_path.read_text(encoding="utf-8"))
    assert request["template_sha256"] == pdf_hash
    field_args = [arg for field_id in request["values"] for arg in ("--field", field_id)]
    blank = invoke([
        "cra-forms", "read-intake", "--pdf", str(pdf_path), "--database", str(database),
        "--template-sha256", pdf_hash, *field_args,
    ])
    assert {field["value_status"] for field in blank["fields"]} == {"blank"}
    output_path = tmp_path / f"t4e-page-filled-{language}.pdf"
    filled = invoke([
        "cra-forms", "fill-intake", "--pdf", str(pdf_path), "--database", str(database),
        "--request", str(request_path), "--output", str(output_path),
    ])
    assert {field["candidate_id"]: field["readback_value"]
            for field in filled["written"]} == request["values"]
    readback = invoke([
        "cra-forms", "read-intake", "--pdf", str(output_path), "--database", str(database),
        "--template-sha256", pdf_hash, *field_args,
    ])
    assert {field["candidate_id"]: field["value"]
            for field in readback["fields"]} == request["values"]

    def unexpected_network(*_args, **_kwargs):
        pytest.fail("offline T4E page replay must use only pinned source artifacts")

    monkeypatch.setattr(module, "fetch_html", unexpected_network)
    monkeypatch.setattr(module, "fetch_pdf", unexpected_network)
    replay = invoke([*arguments, "--offline"])
    Draft202012Validator(result_schema).validate(replay)
    assert replay["status"] == "intake_complete"
    assert replay["landing_sha256"] == landing_hash
    assert replay["artifact_sha256"] == pdf_hash
    assert replay["intake"]["reused_existing_intake"] is True
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_real_t5007_page_auto_selects_fillable_pdf_and_replays_offline(
    tmp_path, monkeypatch, capsys, language,
):
    """A pinned bilingual CRA page selects its fillable edition and replays offline."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    root = Path(__file__).parents[1]
    source = json.loads((root / "data/sources/t5007/source.json").read_text(encoding="utf-8"))
    localized = source["languages"][language]
    html_path = root / localized["landing_snapshot_path"]
    suffix = "e" if language == "en" else "f"
    pdf_path = root / f"data/sources/t5007/t5007-fill-26{suffix}.pdf"
    landing_hash = hashlib.sha256(html_path.read_bytes()).hexdigest()
    pdf_hash = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
    assert landing_hash == localized["landing_sha256"]
    assert pdf_hash == localized["pdf_sha256"]

    def cached_fixture(source_path: Path, cache_dir: Path, digest: str, suffix: str):
        assert hashlib.sha256(source_path.read_bytes()).hexdigest() == digest
        destination = cache_dir / f"{digest}{suffix}"
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(source_path.read_bytes())
        return destination, digest

    monkeypatch.setattr(
        module, "fetch_html",
        lambda _url, directory, **_kwargs: cached_fixture(
            html_path, Path(directory), landing_hash, ".html",
        ),
    )
    monkeypatch.setattr(
        module, "fetch_pdf",
        lambda _url, directory, **_kwargs: cached_fixture(
            pdf_path, Path(directory), pdf_hash, ".pdf",
        ),
    )
    database = tmp_path / "t5007-live-page.sqlite"
    artifact_dir = tmp_path / "t5007-artifacts"
    arguments = [
        "cra-forms", "intake-cra-page", "--url", localized["landing_url"],
        "--form-id", "T5007", "--language", language, "--database", str(database),
        "--artifact-dir", str(artifact_dir), "--include-static-layout",
    ]

    def invoke(argv: list[str]) -> dict:
        monkeypatch.setattr(sys, "argv", argv)
        cli.main()
        return json.loads(capsys.readouterr().out)

    result_schema = json.loads(
        (root / "cra_forms/schemas/cra-page-intake-result.schema.json").read_text()
    )
    acquired = invoke(arguments)
    Draft202012Validator.check_schema(result_schema)
    Draft202012Validator(result_schema).validate(acquired)
    assert acquired["status"] == "intake_complete"
    assert acquired["landing_sha256"] == landing_hash
    assert acquired["pdf_url"] == localized["pdf_url"]
    assert len(acquired["candidate_urls"]) == 2
    assert acquired["intake"]["sha256"] == pdf_hash
    assert acquired["intake"]["static_layout"]["candidate_count"] > 0
    description = describe_intake(database, sha256=pdf_hash)["documents"][0]
    assert description["identity"]["source_title"] == localized["title"]
    assert description["identity"]["source_language"] == language
    landing_evidence = description["landing_evidence"][0]
    assert landing_evidence["language"] == language
    assert landing_evidence["purpose_candidate"] == localized["purpose_candidate"]
    assert len(description["field_candidates"]) == 41

    def unexpected_network(*_args, **_kwargs):
        pytest.fail("offline CRA-page intake must use only its pinned artifacts")

    monkeypatch.setattr(module, "fetch_html", unexpected_network)
    monkeypatch.setattr(module, "fetch_pdf", unexpected_network)
    replay = invoke([*arguments, "--offline"])
    Draft202012Validator(result_schema).validate(replay)
    assert replay["status"] == "intake_complete"
    assert replay["landing_sha256"] == landing_hash
    assert replay["artifact_sha256"] == pdf_hash
    assert replay["intake"]["reused_existing_intake"] is True
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("form_id", ("T776", "T1032", "T4SUM", "T4ASUM", "T5SUM", "T3SUM"))
@pytest.mark.parametrize("language", ("en", "fr"))
def test_t1_supporting_form_cra_page_auto_selects_fillable_pdf_and_replays_offline(
    tmp_path, monkeypatch, capsys, form_id, language,
):
    """Pinned CRA supporting-form pages drive PDF selection and raw intake."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    source = json.loads(
        (ROOT / f"data/sources/t1-inputs/{form_id.lower()}/source.json")
        .read_text(encoding="utf-8")
    )
    localized = source["languages"][language]
    landing_path = ROOT / localized["landing_snapshot_path"]
    pdf_path = ROOT / localized["pdf_path"]
    landing_hash = hashlib.sha256(landing_path.read_bytes()).hexdigest()
    pdf_hash = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
    assert landing_hash == localized["landing_sha256"]
    assert pdf_hash == localized["pdf_sha256"]

    def cached_fixture(source_path: Path, directory: Path, digest: str, suffix: str):
        assert hashlib.sha256(source_path.read_bytes()).hexdigest() == digest
        cached = directory / f"{digest}{suffix}"
        cached.parent.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(source_path.read_bytes())
        return cached, digest

    monkeypatch.setattr(
        module, "fetch_html",
        lambda _url, directory, **_kwargs: cached_fixture(
            landing_path, Path(directory), landing_hash, ".html",
        ),
    )

    def fetch_pdf(url, directory, **_kwargs):
        assert url == localized["pdf_url"]
        return cached_fixture(pdf_path, Path(directory), pdf_hash, ".pdf")

    monkeypatch.setattr(module, "fetch_pdf", fetch_pdf)
    database = tmp_path / f"{form_id.lower()}-page-{language}.sqlite"
    artifact_dir = tmp_path / f"{form_id.lower()}-artifacts-{language}"
    arguments = [
        "cra-forms", "intake-cra-page", "--url", localized["landing_url"],
        "--database", str(database), "--artifact-dir", str(artifact_dir),
    ]
    if form_id == "T3SUM":
        # The page now defaults to 2026; this test pins the 2025 edition.
        arguments.extend(["--source-url", localized["pdf_url"]])

    def invoke(argv: list[str]) -> dict:
        monkeypatch.setattr(sys, "argv", argv)
        cli.main()
        return json.loads(capsys.readouterr().out)

    result_schema = json.loads(
        (ROOT / "cra_forms/schemas/cra-page-intake-result.schema.json")
        .read_text(encoding="utf-8")
    )
    acquired = invoke(arguments)
    validate_contract(result_schema, acquired)
    assert acquired["status"] == "intake_complete"
    assert acquired["identity_method"] == "url_sha256_prefix"
    assert acquired["form_id"] == "CRA-PAGE-" + hashlib.sha256(
        localized["landing_url"].encode("utf-8")
    ).hexdigest()[:16]
    assert acquired["language"] == language
    assert acquired["landing_sha256"] == landing_hash
    assert acquired["pdf_url"] == localized["pdf_url"]
    assert acquired["intake"]["sha256"] == pdf_hash
    assert acquired["page_form_id_candidate"] == {
        "value": form_id,
        "method": "cra_landing_url_slug_v2",
        "review_status": "review_required",
        "source_url": localized["landing_url"],
        "source_sha256": landing_hash,
    }

    description = describe_intake(database, sha256=pdf_hash)["documents"][0]
    assert description["identity"]["source_form_id"] == acquired["form_id"]
    expected_title = localized["title"]
    if not expected_title.upper().startswith(form_id.upper()):
        expected_title = f"{form_id} {expected_title}"
    assert description["identity"]["source_title"] == expected_title
    assert description["identity"]["source_language"] == language
    landing_evidence = description["landing_evidence"][0]
    assert landing_evidence["landing_url"] == localized["landing_url"]
    assert landing_evidence["landing_sha256"] == landing_hash
    assert landing_evidence["language"] == language
    purpose_candidate = landing_evidence["purpose_candidate"].casefold()
    assert purpose_candidate.strip()
    if form_id in {"T4SUM", "T4ASUM", "T5SUM"}:
        # These landing pages have an explicit meta description that is more
        # detailed than the concise purpose note stored in source.json.
        assert landing_evidence["purpose_method"] == "meta_description"
        assert ("sommaire" if language == "fr" else "summary") in purpose_candidate
    else:
        assert landing_evidence["purpose_method"] == localized["purpose_method"]
        assert landing_evidence["purpose_candidate"] == localized["purpose_candidate"]
    assert landing_evidence["review_status"] == "review_required"
    assert any(
        field["printed_identifier"] == {
            "T776": "8141", "T1032": "22", "T4SUM": "14",
            "T4ASUM": "048", "T5SUM": "10", "T3SUM": "10",
        }[form_id]
        and field["localization"]["language"] == language
        for field in description["field_candidates"]
    )

    def unexpected_network(*_args, **_kwargs):
        pytest.fail("offline CRA-page replay must use only pinned source artifacts")

    monkeypatch.setattr(module, "fetch_html", unexpected_network)
    monkeypatch.setattr(module, "fetch_pdf", unexpected_network)
    replay = invoke([*arguments, "--offline"])
    validate_contract(result_schema, replay)
    assert replay["status"] == "intake_complete"
    assert replay["landing_sha256"] == landing_hash
    assert replay["artifact_sha256"] == pdf_hash
    assert replay["intake"]["reused_existing_intake"] is True
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_cra_index_harvest_selects_bilingual_t5007_by_id(tmp_path, monkeypatch, capsys):
    """A CRA form ID drives bilingual page discovery through SQLite intake."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    root = Path(__file__).parents[1]
    inventory_path = root / "specs/evidence/discovery-cra-form-index.json"
    inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
    source = json.loads((root / "data/sources/t5007/source.json").read_text(encoding="utf-8"))
    database = tmp_path / "t5007-by-index.sqlite"
    artifact_dir = tmp_path / "artifacts"

    def cache_fixture(source_path: Path, directory: Path, suffix: str, digest: str):
        assert hashlib.sha256(source_path.read_bytes()).hexdigest() == digest
        destination = directory / f"{digest}{suffix}"
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(source_path.read_bytes())
        return destination, digest

    def fetch_html(url, directory, **_kwargs):
        language = "fr" if "/fr/" in url else "en"
        localized = source["languages"][language]
        return cache_fixture(
            root / localized["landing_snapshot_path"], Path(directory),
            ".html", localized["landing_sha256"],
        )

    def fetch_pdf(url, directory, **_kwargs):
        language = "fr" if url.endswith("26f.pdf") else "en"
        localized = source["languages"][language]
        suffix = "f" if language == "fr" else "e"
        return cache_fixture(
            root / f"data/sources/t5007/t5007-fill-26{suffix}.pdf", Path(directory),
            ".pdf", localized["pdf_sha256"],
        )

    monkeypatch.setattr(module, "fetch_html", fetch_html)
    monkeypatch.setattr(module, "fetch_pdf", fetch_pdf)
    monkeypatch.setattr(sys, "argv", [
        "cra-forms", "harvest-cra-index", "--index-inventory", str(inventory_path),
        "--database", str(database), "--artifact-dir", str(artifact_dir),
        "--form-id", "T5007", "--include-static-layout",
    ])
    cli.main()
    result = json.loads(capsys.readouterr().out)
    schema = json.loads(
        (root / "cra_forms/schemas/harvest-cra-index-result.schema.json").read_text()
    )
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(result)
    assert result["requested"] == 2
    assert result["status_counts"] == {"intake_complete": 2}
    assert result["coverage"]["pending_refresh"] == 0
    by_language = {row["language"]: row for row in result["results"]}
    assert set(by_language) == {"en", "fr"}
    for language, row in by_language.items():
        localized = source["languages"][language]
        assert row["form_id"] == "T5007"
        assert row["landing_url"] == localized["landing_url"]
        assert row["pdf_url"] == localized["pdf_url"]
        assert row["landing_page_purpose_candidate"] == localized["purpose_candidate"]
        assert row["intake"]["sha256"] == localized["pdf_sha256"]
        assert row["intake"]["widget_count"] == 33
        assert row["intake"]["xfa_field_count"] == 41
        assert row["intake"]["static_layout"]["candidate_count"] > 0

    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT language,artifact_sha256 FROM intake_discoveries "
            "WHERE form_id='T5007' ORDER BY language",
        ).fetchall() == [
            ("en", source["languages"]["en"]["pdf_sha256"]),
            ("fr", source["languages"]["fr"]["pdf_sha256"]),
        ]
        assert db.execute("SELECT count(*) FROM intake_index_snapshots").fetchone() == (2,)
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []

    runtime_schema = json.loads(
        (root / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )

    def invoke(arguments: list[str]) -> dict:
        monkeypatch.setattr(sys, "argv", ["cra-forms", *arguments])
        cli.main()
        return json.loads(capsys.readouterr().out)

    for language in ("en", "fr"):
        localized = source["languages"][language]
        template_hash = localized["pdf_sha256"]
        pdf_suffix = "e" if language == "en" else "f"
        pdf = root / f"data/sources/t5007/t5007-fill-26{pdf_suffix}.pdf"
        described = describe_intake(database, sha256=template_hash)["documents"][0]
        selected = {}
        phrases = {
            "10": ("workers' compensation benefits" if language == "en"
                   else "indemnités pour accidents du travail"),
            "11": ("social assistance payments" if language == "en"
                   else "prestations d'assistance sociale"),
        }
        for box, phrase in phrases.items():
            candidate = next(field for field in described["field_candidates"]
                             if field["printed_identifier"] == box
                             and field["value_type_candidate"] == "decimal"
                             and "slip1" in field["source_ref"].casefold())
            assert candidate["localization"]["language"] == language
            assert phrase in candidate["localization"]["description_candidate"].casefold()
            assert candidate["review_status"] == "review_required"
            assert candidate["widget_candidates"][0]["display_bbox"]
            selected[box] = candidate["candidate_id"]

        selected_ids = [selected["10"], selected["11"]]
        blank = invoke([
            "read-intake", "--pdf", str(pdf), "--database", str(database),
            "--template-sha256", template_hash,
            *[part for candidate_id in selected_ids for part in ("--field", candidate_id)],
        ])
        validate_contract(runtime_schema, blank)
        assert all(field["value_status"] == "blank" for field in blank["fields"])

        values = {selected["10"]: "1234.56", selected["11"]: "0.00"}
        request_path = tmp_path / f"t5007-{language}-request.json"
        request_path.write_text(json.dumps({
            "schema_version": "1", "template_sha256": template_hash, "values": values,
        }), encoding="utf-8")
        output = tmp_path / f"t5007-{language}-filled.pdf"
        filled = invoke([
            "fill-intake", "--pdf", str(pdf), "--database", str(database),
            "--request", str(request_path), "--output", str(output),
        ])
        validate_contract(runtime_schema, filled)
        assert {field["candidate_id"]: field["readback_value"]
                for field in filled["written"]} == values
        readback = invoke([
            "read-intake", "--pdf", str(output), "--database", str(database),
            "--template-sha256", template_hash,
            *[part for candidate_id in selected_ids for part in ("--field", candidate_id)],
        ])
        validate_contract(runtime_schema, readback)
        assert {field["candidate_id"]: field["value"] for field in readback["fields"]} == values
        assert all(field["evidence"][0]["bbox"] for field in readback["fields"])
        with sqlite3.connect(database) as db:
            assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_cra_index_harvest_t5_duplicate_slip_box13_roundtrips(tmp_path, monkeypatch, capsys):
    """The same ID-driven pipeline handles T5's editable slip and two mirrors."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    root = Path(__file__).parents[1]
    inventory_path = root / "specs/evidence/discovery-cra-form-index.json"
    manifests = {
        language: json.loads(
            (root / f"data/sources/t5/t5-fill-25{suffix}.manifest.json").read_text(encoding="utf-8")
        )
        for language, suffix in (("en", "e"), ("fr", "f"))
    }
    database = tmp_path / "t5-by-index.sqlite"
    artifact_dir = tmp_path / "artifacts"

    def cache_fixture(source_path: Path, directory: Path, suffix: str, digest: str):
        assert hashlib.sha256(source_path.read_bytes()).hexdigest() == digest
        destination = directory / f"{digest}{suffix}"
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(source_path.read_bytes())
        return destination, digest

    def fetch_html(url, directory, **_kwargs):
        language = "fr" if "/fr/" in url else "en"
        source = manifests[language]["localization_sources"][0]
        page_path = root / source["artifact_path"]
        return cache_fixture(page_path, Path(directory), ".html", source["source_sha256"])

    def fetch_pdf(url, directory, **_kwargs):
        language = "fr" if url.endswith("25f.pdf") else "en"
        manifest = manifests[language]
        pdf_suffix = "f" if language == "fr" else "e"
        pdf_path = root / f"data/sources/t5/t5-fill-25{pdf_suffix}.pdf"
        assert url == manifest["source_url"]
        return cache_fixture(pdf_path, Path(directory), ".pdf", manifest["sha256"])

    monkeypatch.setattr(module, "fetch_html", fetch_html)
    monkeypatch.setattr(module, "fetch_pdf", fetch_pdf)
    monkeypatch.setattr(sys, "argv", [
        "cra-forms", "harvest-cra-index", "--index-inventory", str(inventory_path),
        "--database", str(database), "--artifact-dir", str(artifact_dir), "--form-id", "T5",
    ])
    cli.main()
    harvest = json.loads(capsys.readouterr().out)
    assert harvest["requested"] == 2
    assert harvest["status_counts"] == {"intake_complete": 2}
    by_language = {row["language"]: row for row in harvest["results"]}
    assert set(by_language) == {"en", "fr"}

    runtime_schema = json.loads(
        (root / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )

    def invoke(arguments: list[str]) -> dict:
        monkeypatch.setattr(sys, "argv", ["cra-forms", *arguments])
        cli.main()
        return json.loads(capsys.readouterr().out)

    for language, suffix in (("en", "e"), ("fr", "f")):
        manifest = manifests[language]
        pdf = root / f"data/sources/t5/t5-fill-25{suffix}.pdf"
        description = describe_intake(database, sha256=manifest["sha256"])["documents"][0]
        box13 = [field for field in description["field_candidates"]
                 if field["printed_identifier"] == "13"
                 and field["value_type_candidate"] == "decimal"
                 and ".Box13." in field["source_ref"]]
        editable = next(field for field in box13 if ".Slip1." in field["source_ref"])
        mirrors = [field for field in box13 if field is not editable]
        assert len(mirrors) == 2
        assert editable["localization"]["language"] == language
        assert all(field["review_status"] == "review_required" for field in box13)
        assert all(field["widget_candidates"][0]["display_bbox"] for field in box13)
        candidate_ids = [editable["candidate_id"], *(field["candidate_id"] for field in mirrors)]

        blank = invoke([
            "read-intake", "--pdf", str(pdf), "--database", str(database),
            "--template-sha256", manifest["sha256"],
            *[part for candidate_id in candidate_ids for part in ("--field", candidate_id)],
        ])
        validate_contract(runtime_schema, blank)
        assert all(field["value_status"] == "blank" for field in blank["fields"])
        assert [field["binding_status_candidate"] for field in blank["fields"]] == [
            "shared_candidate", "shared_protected_mirror", "shared_protected_mirror",
        ]

        value = "456.78"
        request_path = tmp_path / f"t5-{language}-fill.json"
        request_path.write_text(json.dumps({
            "schema_version": "1", "template_sha256": manifest["sha256"],
            "values": {editable["candidate_id"]: value},
        }), encoding="utf-8")
        output = tmp_path / f"t5-{language}-filled.pdf"
        filled = invoke([
            "fill-intake", "--pdf", str(pdf), "--database", str(database),
            "--request", str(request_path), "--output", str(output),
        ])
        validate_contract(runtime_schema, filled)
        assert len(filled["written"]) == 1
        assert filled["written"][0]["readback_value"] == value
        assert len(filled["written"][0]["shared_dataset_pdf_field_names"]) == 3

        readback = invoke([
            "read-intake", "--pdf", str(output), "--database", str(database),
            "--template-sha256", manifest["sha256"],
            *[part for candidate_id in candidate_ids for part in ("--field", candidate_id)],
        ])
        validate_contract(runtime_schema, readback)
        assert [field["value"] for field in readback["fields"]] == [value, value, value]
        assert all(field["evidence"][0]["bbox"] for field in readback["fields"])

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_index_harvest_finds_pdf_and_runs_manifest_free_intake(tmp_path, monkeypatch):
    original_ingest = module.ingest_unclassified_pdf
    page_file = tmp_path / "page.html"
    page_file.write_text('''<html><head><meta name="description" content="Report employment income and deductions." /></head>
      <main><h1>T4 Statement</h1><p>Use this form to report employment income.</p>
      <a href="https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t4/t4-fill-26e.pdf">2026 - Fillable PDF</a>
      <a href="https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t4/t4-fill-25e.pdf">2025 - Fillable PDF</a>
      </main></html>''', encoding="utf-8")
    pdf_file = tmp_path / "t4.pdf"
    _write_fixture_pdf(
        pdf_file,
        text=[(50, 50, "T4 Statement of Remuneration Paid"),
              (50, 100, "Taxable amount line 12345")],
        rectangles=[(250, 85, 330, 109)],
    )

    landing_hash = hashlib.sha256(page_file.read_bytes()).hexdigest()
    index_snapshot = tmp_path / "index-en.html"
    landing_url = "https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t4.html"
    index_snapshot.write_text(f'''<table><thead><tr><th>Number</th><th>Title</th><th>Last update</th></tr></thead>
      <tbody><tr><td><a href="{landing_url}">T4</a></td>
      <td>T4 Statement of Remuneration Paid</td><td>2025-01-01</td></tr></tbody></table>''', encoding="utf-8")
    index_hash = hashlib.sha256(index_snapshot.read_bytes()).hexdigest()
    monkeypatch.setattr(module, "fetch_html", lambda *_args, **_kwargs: (page_file, landing_hash))
    monkeypatch.setattr(module, "fetch_pdf", lambda *_args, **_kwargs: (pdf_file, "unused"))
    inventory = {"operation": "discover_cra_form_index", "sources": [{
        "language": "en", "url": "https://www.canada.ca/en/revenue-agency/services/forms-publications/forms.html",
        "sha256": index_hash, "artifact_path": str(index_snapshot), "entry_count": 1,
    }], "entries": [{
        "form_id": "T4", "languages": {"en": {
            "title": "T4 Statement of Remuneration Paid",
            "landing_url": landing_url, "last_updated": "2025-01-01",
            "listed_status": "listed_candidate",
        }},
    }]}

    database = tmp_path / "catalog.sqlite"
    result = module.harvest_index_pdfs(inventory, database, tmp_path / "artifacts")

    assert result["status_counts"] == {"intake_complete": 1}
    assert result["results"][0]["intake"]["detected_form_id"] == "T4"
    with sqlite3.connect(database) as db:
        row = db.execute("SELECT form_id,language,status,landing_sha256,index_url,index_sha256,artifact_sha256 FROM intake_discoveries").fetchone()
        assert row == ("T4", "en", "intake_complete", landing_hash,
                       "https://www.canada.ca/en/revenue-agency/services/forms-publications/forms.html", index_hash,
                       result["results"][0]["intake"]["sha256"])
        landing = db.execute(
            "SELECT landing_page_heading_candidate,landing_page_meta_description_candidate,"
            "landing_page_purpose_candidate,landing_page_purpose_method,landing_page_paragraphs_json,"
            "landing_evidence_method,landing_evidence_version,landing_evidence_review_status "
            "FROM intake_discoveries"
        ).fetchone()
        assert landing == (
            "T4 Statement", "Report employment income and deductions.",
            "Report employment income and deductions.", "meta_description",
            '["Use this form to report employment income."]', "meta_description",
            module.LANDING_EVIDENCE_VERSION, "review_required",
        )
        document = db.execute("SELECT source_form_id,source_language,source_title,source_landing_url FROM intake_documents").fetchone()
        assert document == (
            "T4", "en", "T4 Statement of Remuneration Paid",
            "https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t4.html",
        )
        source = db.execute(
            "SELECT source_form_id,language,source_title,landing_url,landing_sha256,discovery_method "
            "FROM intake_document_sources"
        ).fetchone()
        assert source == (
            "T4", "en", "T4 Statement of Remuneration Paid",
            "https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t4.html",
            landing_hash, "cra_index",
        )
        assert json.loads(db.execute("SELECT candidate_urls FROM intake_discoveries").fetchone()[0]) == [
            "https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t4/t4-fill-26e.pdf",
            "https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t4/t4-fill-25e.pdf",
        ]
        selected_pdf, digest = db.execute(
            "SELECT pdf_url,artifact_sha256 FROM intake_discoveries"
        ).fetchone()
        assert selected_pdf.endswith("t4-fill-26e.pdf")
        assert digest == result["results"][0]["intake"]["sha256"]
    static_upgrade = module.harvest_index_pdfs(
        inventory, database, tmp_path / "artifacts", include_static_layout=True,
    )
    assert static_upgrade["requested"] == 1
    assert static_upgrade["results"][0]["intake"]["static_layout"]["candidate_count"] == 1
    with sqlite3.connect(database) as db:
        static_row = db.execute(
            "SELECT label_text_candidate,printed_identifier_candidates_json,value_type_guess "
            "FROM static_layout_candidates"
        ).fetchone()
        assert static_row == ("Taxable amount line 12345", '["12345"]', "decimal")
        assert db.execute("SELECT static_layout_version FROM intake_discoveries").fetchone()[0] == \
            module.STATIC_LAYOUT_EXTRACTOR_VERSION
        db.execute("UPDATE intake_discoveries SET landing_evidence_version=NULL")
    def unexpected_pdf_reingest(*_args, **_kwargs):
        raise AssertionError("landing-evidence-only upgrade reparsed an unchanged PDF")
    monkeypatch.setattr(module, "ingest_unclassified_pdf", unexpected_pdf_reingest)
    evidence_upgrade = module.harvest_index_pdfs(inventory, database, tmp_path / "artifacts")
    assert evidence_upgrade["requested"] == 1
    assert evidence_upgrade["results"][0]["upgrade_mode"] == "landing_evidence_only"
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT static_layout_version,landing_evidence_version FROM intake_discoveries").fetchone() == (
            module.STATIC_LAYOUT_EXTRACTOR_VERSION, module.LANDING_EVIDENCE_VERSION,
        )
        assert db.execute("SELECT count(*) FROM static_layout_runs").fetchone()[0] == 1
    description = describe_intake(database, form_id="T4", language="en")
    schema = json.loads((Path(__file__).parents[1] / "cra_forms/schemas/generic-intake-result.schema.json").read_text())
    Draft202012Validator(schema).validate(description)
    landing_evidence = description["documents"][0]["landing_evidence"]
    assert len(landing_evidence) == 1
    assert landing_evidence[0]["title_candidate"] == "T4 Statement of Remuneration Paid"
    assert landing_evidence[0]["purpose_candidate"] == "Report employment income and deductions."
    assert landing_evidence[0]["purpose_method"] == "meta_description"
    assert landing_evidence[0]["landing_sha256"] == landing_hash
    with sqlite3.connect(database) as db:
        db.execute("UPDATE intake_discoveries SET landing_evidence_version=NULL")
    static_current_upgrade = module.harvest_index_pdfs(
        inventory, database, tmp_path / "artifacts", include_static_layout=True,
    )
    assert static_current_upgrade["requested"] == 1
    assert static_current_upgrade["results"][0]["upgrade_mode"] == "landing_evidence_only"
    assert static_current_upgrade["results"][0]["static_layout_version"] == \
        module.STATIC_LAYOUT_EXTRACTOR_VERSION
    replay = module.harvest_index_pdfs(
        inventory, database, tmp_path / "artifacts", include_static_layout=True,
    )
    assert replay["status_counts"] == {}
    assert replay["skipped_already_complete"] == 1
    assert replay["skipped_terminal_outcomes"] == 1

    # A current discovery row can still point at a stale, shared PDF document
    # row. The batch skip gate must inspect the document extractor version.
    artifact_sha = result["results"][0]["intake"]["sha256"]
    artifact_cache = tmp_path / "artifacts" / "pdf" / f"{artifact_sha}.pdf"
    artifact_cache.parent.mkdir(parents=True, exist_ok=True)
    artifact_cache.write_bytes(pdf_file.read_bytes())
    html_cache = tmp_path / "artifacts" / "html" / f"{landing_hash}.html"
    html_cache.parent.mkdir(parents=True, exist_ok=True)
    html_cache.write_bytes(page_file.read_bytes())
    with sqlite3.connect(database) as db:
        db.execute("UPDATE intake_documents SET extractor_version='4' WHERE sha256=?", (artifact_sha,))
    monkeypatch.setattr(module, "ingest_unclassified_pdf", original_ingest)
    monkeypatch.setattr(
        module, "fetch_pdf",
        lambda *_args, **_kwargs: pytest.fail("stale offline refresh must use the pinned PDF cache"),
    )
    stale_document_refresh = module.harvest_index_pdfs(
        inventory, database, tmp_path / "artifacts", offline=True,
    )
    assert stale_document_refresh["requested"] == 1
    assert stale_document_refresh["status_counts"] == {"intake_complete": 1}, stale_document_refresh["results"][0].get("error")
    assert "reused_existing_intake" not in stale_document_refresh["results"][0]["intake"]
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT extractor_version FROM intake_documents WHERE sha256=?", (artifact_sha,),
        ).fetchone() == (module.INTAKE_EXTRACTOR_VERSION,)

    # A completed record made by the former selector must be reconsidered;
    # simulate its persisted choice as the archived 2025 PDF and verify the
    # current year-first selector promotes 2026 on the next online run.
    with sqlite3.connect(database) as db:
        db.execute(
            "UPDATE intake_discoveries SET pdf_url=?,pdf_selection_version='hash-verified-tie-v1' "
            "WHERE form_id='T4' AND language='en'",
            ("https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t4/t4-fill-25e.pdf",),
        )
    monkeypatch.setattr(
        module, "fetch_pdf",
        lambda *_args, **_kwargs: (pdf_file, hashlib.sha256(pdf_file.read_bytes()).hexdigest()),
    )
    selector_refresh = module.harvest_index_pdfs(inventory, database, tmp_path / "artifacts")
    assert selector_refresh["requested"] == 1
    assert selector_refresh["results"][0]["pdf_url"].endswith("t4-fill-26e.pdf")
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT pdf_url,pdf_selection_version FROM intake_discoveries WHERE form_id='T4' AND language='en'"
        ).fetchone() == (
            "https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t4/t4-fill-26e.pdf",
            module.PDF_SELECTION_VERSION,
        )

    # Unrelated index edits do not refresh this form, but a changed entry does.
    index_snapshot.write_text(index_snapshot.read_text(encoding="utf-8") + "\n<!-- snapshot-only change -->\n", encoding="utf-8")
    inventory["sources"][0]["sha256"] = hashlib.sha256(index_snapshot.read_bytes()).hexdigest()
    unrelated_index_refresh = module.harvest_index_pdfs(
        inventory, database, tmp_path / "artifacts", offline=True,
    )
    assert unrelated_index_refresh["requested"] == 0
    assert unrelated_index_refresh["source_changed_refreshes"] == 0

    # A changed hash-pinned entry invalidates the completed-row skip, even
    # when the PDF and landing page remain pinned and unchanged.
    index_snapshot.write_text(f'''<table><thead><tr><th>Number</th><th>Title</th><th>Last update</th></tr></thead>
      <tbody><tr><td><a href="{landing_url}">T4</a></td>
      <td>T4 Statement of Remuneration Paid</td><td>2026-01-01</td></tr></tbody></table>''', encoding="utf-8")
    changed_index_hash = hashlib.sha256(index_snapshot.read_bytes()).hexdigest()
    inventory["sources"][0]["sha256"] = changed_index_hash
    inventory["entries"][0]["languages"]["en"]["last_updated"] = "2026-01-01"
    changed_index_refresh = module.harvest_index_pdfs(
        inventory, database, tmp_path / "artifacts", offline=True,
    )
    assert changed_index_refresh["requested"] == 1
    assert changed_index_refresh["source_changed_refreshes"] == 1
    assert changed_index_refresh["results"][0]["refresh_reason"] == "index_entry_changed"
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT index_sha256 FROM intake_discoveries").fetchone() == (changed_index_hash,)

    # A fast landing-only refresh must retain PDF/XFA purpose evidence when
    # the refreshed landing page and persisted first-page text have no purpose.
    no_purpose_html = "<html><body><h1>T4 Statement</h1></body></html>".encode()
    no_purpose_hash = hashlib.sha256(no_purpose_html).hexdigest()
    html_cache = tmp_path / "artifacts" / "html"
    html_cache.mkdir(parents=True, exist_ok=True)
    (html_cache / f"{no_purpose_hash}.html").write_bytes(no_purpose_html)
    cached_xfa_purpose = "Complete this form to report employment income."
    with sqlite3.connect(database) as db:
        db.execute(
            "UPDATE intake_discoveries SET landing_sha256=?,landing_page_purpose_candidate=?,"
            "landing_page_purpose_method='pdf-xfa-template-purpose-instruction-v1',"
            "landing_evidence_version=NULL WHERE form_id='T4' AND language='en'",
            (no_purpose_hash, cached_xfa_purpose),
        )
        db.execute(
            "UPDATE intake_document_sources SET landing_sha256=? "
            "WHERE source_form_id='T4' AND language='en'",
            (no_purpose_hash,),
        )
    preserved = module.harvest_index_pdfs(
        inventory, database, tmp_path / "artifacts", offline=True, landing_evidence_only=True,
    )
    assert preserved["requested"] == 1
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT landing_page_purpose_candidate,landing_page_purpose_method "
            "FROM intake_discoveries WHERE form_id='T4' AND language='en'"
        ).fetchone() == (cached_xfa_purpose, "pdf-xfa-template-purpose-instruction-v1")


@pytest.mark.parametrize("identical_pdf_bytes", [True, False])
def test_tied_pdf_candidates_are_resolved_only_when_content_hashes_match(
    tmp_path, monkeypatch, identical_pdf_bytes,
):
    landing_url = "https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t4.html"
    pdf_urls = [
        "https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t4/t4-fill-25e.pdf",
        "https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t4/t4-fill-12-25e.pdf",
    ]
    page_file = tmp_path / "t4.html"
    page_file.write_text(
        "<html><main><h1>T4</h1>" + "".join(
            f'<a href="{url}">2025 Fillable PDF</a>' for url in pdf_urls
        ) + "</main></html>", encoding="utf-8",
    )
    pdf_paths = []
    for index, text in enumerate(("T4 current", "T4 current" if identical_pdf_bytes else "T4 different")):
        path = tmp_path / f"candidate-{index}.pdf"
        _write_fixture_pdf(path, text=[(50, 50, text)])
        pdf_paths.append(path)
    landing_hash = hashlib.sha256(page_file.read_bytes()).hexdigest()
    index_snapshot = tmp_path / "index.html"
    index_snapshot.write_text(
        "<table><thead><tr><th>Number</th><th>Title</th><th>Last update</th></tr></thead>"
        f"<tbody><tr><td><a href=\"{landing_url}\">T4</a></td>"
        "<td>T4 Statement of Remuneration Paid</td><td>2025-01-01</td></tr></tbody></table>",
        encoding="utf-8",
    )
    index_hash = hashlib.sha256(index_snapshot.read_bytes()).hexdigest()
    monkeypatch.setattr(module, "fetch_html", lambda *_args, **_kwargs: (page_file, landing_hash))
    fetched = []
    candidate_mode = {"identical": identical_pdf_bytes}

    def fetch_candidate(url, _directory):
        fetched.append(url)
        index = pdf_urls.index(url)
        path = pdf_paths[0] if candidate_mode["identical"] else pdf_paths[index]
        return path, hashlib.sha256(path.read_bytes()).hexdigest()

    monkeypatch.setattr(module, "fetch_pdf", fetch_candidate)
    inventory = {
        "operation": "discover_cra_form_index",
        "sources": [{
            "language": "en", "url": module.INDEX_URLS["en"], "sha256": index_hash,
            "artifact_path": str(index_snapshot), "entry_count": 1,
        }],
        "entries": [{"form_id": "T4", "languages": {"en": {
            "title": "T4 Statement of Remuneration Paid", "landing_url": landing_url,
            "last_updated": "2025-01-01", "listed_status": "listed_candidate",
        }}}],
    }

    result = module.harvest_index_pdfs(inventory, tmp_path / "catalog.sqlite", tmp_path / "artifacts")
    assert fetched == pdf_urls
    if identical_pdf_bytes:
        assert result["status_counts"] == {"intake_complete": 1}
        assert result["results"][0]["pdf_url"] == pdf_urls[0]
        pinned_digest = hashlib.sha256(pdf_paths[0].read_bytes()).hexdigest()
        assert result["results"][0]["intake"]["sha256"] == pinned_digest
        cached_pdf = tmp_path / "artifacts" / "pdf" / f"{pinned_digest}.pdf"
        cached_pdf.parent.mkdir(parents=True, exist_ok=True)
        cached_pdf.write_bytes(pdf_paths[0].read_bytes())
        cached_html = tmp_path / "artifacts" / "html" / f"{landing_hash}.html"
        cached_html.parent.mkdir(parents=True, exist_ok=True)
        cached_html.write_bytes(page_file.read_bytes())
        with sqlite3.connect(tmp_path / "catalog.sqlite") as db:
            db.execute("UPDATE intake_discoveries SET landing_evidence_version=NULL")
        fetched.clear()
        monkeypatch.setattr(
            module, "fetch_pdf",
            lambda *_args, **_kwargs: pytest.fail("offline replay must reuse the pinned tie selection"),
        )
        replay = module.harvest_index_pdfs(
            inventory, tmp_path / "catalog.sqlite", tmp_path / "artifacts", offline=True,
        )
        assert replay["status_counts"] == {"intake_complete": 1}
        assert replay["results"][0]["pdf_url"] == pdf_urls[0]
        assert replay["results"][0]["intake"]["sha256"] == pinned_digest
        assert fetched == []
    else:
        assert result["status_counts"] == {"ambiguous_pdf_candidates": 1}
        assert "pdf_url" not in result["results"][0]
        assert "intake" not in result["results"][0]
        with sqlite3.connect(tmp_path / "catalog.sqlite") as db:
            assert db.execute(
                "SELECT pdf_selection_version FROM intake_discoveries WHERE form_id='T4'"
            ).fetchone() == (module.PDF_SELECTION_VERSION,)
            # An ambiguity recorded by an older resolver is reconsidered once.
            db.execute("UPDATE intake_discoveries SET pdf_selection_version='legacy'")
        candidate_mode["identical"] = True
        fetched.clear()
        retry = module.harvest_index_pdfs(
            inventory, tmp_path / "catalog.sqlite", tmp_path / "artifacts",
        )
        assert retry["status_counts"] == {"intake_complete": 1}
        assert fetched == pdf_urls


def test_explicit_pdf_selection_resolves_a_reviewed_index_ambiguity(
    tmp_path, monkeypatch,
):
    landing_url = "https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t4.html"
    pdf_urls = [
        "https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t4/t4-fill-23e.pdf",
        "https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t4/t4-fill-04-23e.pdf",
    ]
    page_file = tmp_path / "t4-review.html"
    page_file.write_text(
        "<html><main><h1>T4</h1>" + "".join(
            f'<a href="{url}">2023 Fillable PDF</a>' for url in pdf_urls
        ) + "</main></html>", encoding="utf-8",
    )
    pdf_paths = []
    for label in ("January edition", "April revised edition"):
        path = tmp_path / f"{label.split()[0]}.pdf"
        _write_fixture_pdf(path, text=[(50, 50, f"T4 {label}")])
        pdf_paths.append(path)
    landing_hash = hashlib.sha256(page_file.read_bytes()).hexdigest()
    index_snapshot = tmp_path / "index-en.html"
    index_snapshot.write_text(
        "<table><thead><tr><th>Number</th><th>Title</th><th>Last update</th></tr></thead>"
        f'<tbody><tr><td><a href="{landing_url}">T4</a></td>'
        "<td>T4 Statement of Remuneration Paid</td><td>2023-05-05</td></tr></tbody></table>",
        encoding="utf-8",
    )
    index_hash = hashlib.sha256(index_snapshot.read_bytes()).hexdigest()
    monkeypatch.setattr(module, "fetch_html", lambda *_args, **_kwargs: (page_file, landing_hash))

    def fetch_candidate(url, _directory):
        path = pdf_paths[pdf_urls.index(url)]
        return path, hashlib.sha256(path.read_bytes()).hexdigest()

    monkeypatch.setattr(module, "fetch_pdf", fetch_candidate)
    inventory = {
        "operation": "discover_cra_form_index",
        "sources": [{
            "language": "en", "url": module.INDEX_URLS["en"], "sha256": index_hash,
            "artifact_path": str(index_snapshot), "entry_count": 1,
        }],
        "entries": [{"form_id": "T4", "languages": {"en": {
            "title": "T4 Statement of Remuneration Paid", "landing_url": landing_url,
            "last_updated": "2023-05-05", "listed_status": "listed_candidate",
        }}}],
    }

    database = tmp_path / "catalog.sqlite"
    result = module.harvest_index_pdfs(
        inventory, database, tmp_path / "artifacts",
        pdf_selections={("T4", "en"): pdf_urls[1]},
    )

    assert result["status_counts"] == {"intake_complete": 1}
    assert result["results"][0]["pdf_url"] == pdf_urls[1]
    assert result["results"][0]["pdf_selection_method"] == "explicit_source_selection"
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT pdf_url,status,pdf_selection_method FROM intake_discoveries WHERE form_id='T4'"
        ).fetchone() == (pdf_urls[1], "intake_complete", "explicit_source_selection")


def test_harvest_index_cli_parses_explicit_pdf_selections(tmp_path, monkeypatch, capsys):
    inventory_path = tmp_path / "inventory.json"
    inventory_path.write_text(json.dumps({"operation": "discover_cra_form_index", "entries": []}))
    captured = {}

    def harvest(_inventory, database, artifact_dir, **kwargs):
        captured.update(kwargs)
        kwargs["progress_callback"]({
            "phase": "entry_saved",
            "completed": 1, "total": 1, "form_id": "T4", "language": "en",
            "status": "intake_complete", "status_counts": {"intake_complete": 1},
        })
        return {
            "contract_version": "1", "operation": "harvest-cra-index",
            "requested": 0, "skipped_already_complete": 0,
            "skipped_terminal_outcomes": 0, "source_changed_refreshes": 0,
            "workers": kwargs["workers"], "offline": kwargs["offline"],
            "status_counts": {},
            "coverage": {
                "indexed_form_languages": 0, "discovery_rows_present": 0,
                "outcome_counts": {}, "current_intake_complete": 0,
                "current_terminal_nonpdf": 0, "pending_refresh": 0,
            },
            "results": [], "database": str(database),
        }

    monkeypatch.setattr(cli, "harvest_index_pdfs", harvest)
    selected = "https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t4/t4-fill-04-23e.pdf"
    monkeypatch.setattr(sys, "argv", [
        "cra-forms", "harvest-cra-index", "--index-inventory", str(inventory_path),
        "--database", str(tmp_path / "catalog.sqlite"), "--form-id", "T4",
        "--select-pdf", f"T4:en={selected}",
    ])

    cli.main()

    assert captured["pdf_selections"] == {("T4", "en"): selected}
    captured_output = capsys.readouterr()
    assert json.loads(captured_output.out)["operation"] == "harvest-cra-index"
    progress = json.loads(captured_output.err)
    assert progress == {
        "contract_version": "1", "operation": "harvest-cra-index-progress",
        "phase": "entry_saved",
        "completed": 1, "total": 1,
        "form_id": "T4", "language": "en", "status": "intake_complete",
        "status_counts": {"intake_complete": 1},
    }
    progress_schema = json.loads(
        (ROOT / "cra_forms/schemas/harvest-cra-index-progress.schema.json").read_text()
    )
    Draft202012Validator.check_schema(progress_schema)
    Draft202012Validator(progress_schema).validate(progress)
    assert progress_schema == json.loads(
        (ROOT / "specs/schemas/harvest-cra-index-progress.schema.json").read_text()
    )


def test_parallel_batches_skip_no_pdf_and_retry_transient_failures(tmp_path, monkeypatch, capsys):
    pdf = tmp_path / "shared.pdf"
    _write_fixture_pdf(
        pdf, text=[(48, 48, "CRA Form T4 - 2026"),
                  (48, 100, "Taxable amount line 12345")],
        rectangles=[(250, 85, 330, 109)],
    )
    landing_urls = {
        form_id: f"https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/{form_id.lower()}.html"
        for form_id in ("T3", "T4", "T5")
    }
    page_file = tmp_path / "landing.html"
    page_file.write_text('''<main><h1>Current form</h1><p>Page purpose fallback text.</p>
      <a href="https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/shared-fill-26e.pdf">2026 - Fillable PDF</a>
      </main>''', encoding="utf-8")
    no_pdf_file = tmp_path / "no-pdf.html"
    no_pdf_file.write_text("<main><h1>Archived information</h1></main>", encoding="utf-8")
    attempts = {}

    def fake_fetch_html(url, *_args, **_kwargs):
        attempts[url] = attempts.get(url, 0) + 1
        if url == landing_urls["T3"]:
            return no_pdf_file, "c" * 64
        if url == landing_urls["T5"]:
            # Force completion order to differ from inventory order on batch two.
            time.sleep(0.5)
        if url == landing_urls["T4"] and attempts[url] == 1:
            raise OSError("temporary network failure")
        return page_file, "b" * 64

    monkeypatch.setattr(module, "fetch_html", fake_fetch_html)
    monkeypatch.setattr(module, "fetch_pdf", lambda *_args, **_kwargs: (pdf, "unused"))

    index_snapshot = tmp_path / "index-en.html"
    rows = "".join(
        f'<tr><td><a href="{url}">{form_id}</a></td><td>{form_id} information return</td><td>2025-01-01</td></tr>'
        for form_id, url in landing_urls.items()
    )
    index_snapshot.write_text(
        "<table><thead><tr><th>Number</th><th>Title</th><th>Last update</th></tr></thead>"
        f"<tbody>{rows}</tbody></table>", encoding="utf-8")
    index_hash = hashlib.sha256(index_snapshot.read_bytes()).hexdigest()
    inventory = {
        "operation": "discover_cra_form_index",
        "sources": [{
            "language": "en", "url": "https://www.canada.ca/en/revenue-agency/services/forms-publications/forms.html",
            "sha256": index_hash, "artifact_path": str(index_snapshot), "entry_count": 3,
        }],
        "entries": [{
            "form_id": form_id,
            "languages": {"en": {"title": f"{form_id} information return", "landing_url": url,
                                   "last_updated": "2025-01-01", "listed_status": "listed_candidate"}},
        } for form_id, url in landing_urls.items()],
    }
    database = tmp_path / "batch.sqlite"

    progress_events = []
    first = module.harvest_index_pdfs(
        inventory, database, tmp_path / "artifacts", limit=2, workers=2,
        progress_callback=progress_events.append,
    )
    result_schema = json.loads(Path("cra_forms/schemas/harvest-cra-index-result.schema.json").read_text())
    Draft202012Validator.check_schema(result_schema)
    Draft202012Validator(result_schema).validate(first)
    validate_contract(result_schema, first)
    second_progress = []

    def verify_saved_progress(event):
        with module.SQLITE_WRITE_LOCK, sqlite3.connect(database) as db:
            saved_status = db.execute(
                "SELECT status FROM intake_discoveries WHERE form_id=? AND language=?",
                (event["form_id"], event["language"]),
            ).fetchone()
        assert saved_status == (event["status"],)
        second_progress.append(event)

    second = module.harvest_index_pdfs(
        inventory, database, tmp_path / "artifacts", limit=2, workers=2,
        include_static_layout=True, progress_callback=verify_saved_progress,
    )
    third = module.harvest_index_pdfs(
        inventory, database, tmp_path / "artifacts", limit=2, workers=2,
        include_static_layout=True,
    )

    assert first["requested"] == 2
    assert first["workers"] == 2
    assert [event["completed"] for event in progress_events] == [1, 2]
    assert {event["form_id"] for event in progress_events} == {"T3", "T4"}
    assert all(event["total"] == 2 for event in progress_events)
    assert all(event["phase"] == "entry_saved" for event in progress_events)
    assert all(sum(event["status_counts"].values()) == event["completed"]
               for event in progress_events)
    assert first["status_counts"] == {"no_pdf_link": 1, "discovery_failed": 1}
    assert first["coverage"] == {
        "indexed_form_languages": 3,
        "discovery_rows_present": 2,
        "outcome_counts": {"no_pdf_link": 1, "discovery_failed": 1, "not_started": 1},
        "current_intake_complete": 0,
        "current_terminal_nonpdf": 1,
        "pending_refresh": 2,
    }
    assert [row["form_id"] for row in first["results"]] == ["T3", "T4"]
    assert second["requested"] == 2
    assert second["skipped_already_complete"] == 0
    assert second["skipped_terminal_outcomes"] == 1
    assert [event["form_id"] for event in second_progress] == ["T4", "T5"]
    assert [row["form_id"] for row in second["results"]] == ["T5", "T4"]
    assert second["status_counts"] == {"intake_complete": 2}, second["results"]
    assert second["coverage"]["pending_refresh"] == 0
    assert second["coverage"]["current_intake_complete"] == 2
    assert second["coverage"]["current_terminal_nonpdf"] == 1
    assert all(row["intake"]["static_layout"]["candidate_count"] == 1 for row in second["results"])
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT landing_page_purpose_candidate,landing_page_purpose_method,landing_evidence_review_status "
            "FROM intake_discoveries WHERE form_id='T4'"
        ).fetchone() == ("Page purpose fallback text.", "first_intro_paragraph", "review_required")
    assert third["requested"] == 0
    assert third["skipped_already_complete"] == 2
    assert third["skipped_terminal_outcomes"] == 3
    assert third["coverage"]["pending_refresh"] == 0
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT status,count(*) FROM intake_discoveries GROUP BY status ORDER BY status").fetchall() == [
            ("intake_complete", 2), ("no_pdf_link", 1),
        ]
        assert db.execute("SELECT count(*) FROM intake_documents").fetchone()[0] == 1
        assert db.execute("SELECT count(*) FROM intake_document_sources").fetchone()[0] == 2
        assert db.execute("SELECT count(*) FROM static_layout_runs").fetchone()[0] == 1
        assert db.execute("SELECT count(*) FROM static_layout_candidates").fetchone()[0] == 1
        assert db.execute("SELECT count(DISTINCT static_layout_version) FROM intake_discoveries "
                          "WHERE status='intake_complete'").fetchone()[0] == 1

    inventory_path = tmp_path / "index-inventory.json"
    inventory_path.write_text(json.dumps(inventory), encoding="utf-8")
    monkeypatch.setattr(cli, "harvest_index_pdfs", lambda *_args, **_kwargs: first)
    monkeypatch.setattr(sys, "argv", [
        "cra-forms", "harvest-cra-index", "--index-inventory", str(inventory_path),
        "--database", str(database), "--artifact-dir", str(tmp_path / "artifacts"),
    ])
    cli.main()
    cli_result = json.loads(capsys.readouterr().out)
    validate_contract(result_schema, cli_result)
    assert cli_result == first

    malformed_result = {**first, "operation": "invalid"}
    monkeypatch.setattr(cli, "harvest_index_pdfs", lambda *_args, **_kwargs: malformed_result)
    with pytest.raises(SystemExit) as failure:
        cli.main()
    captured = capsys.readouterr()
    assert failure.value.code == 2
    assert captured.out == ""
    assert json.loads(captured.err)["error"]["code"] == "COMMAND_FAILED"


def test_offline_harvest_replays_stale_extractor_from_hash_pinned_artifacts(tmp_path, monkeypatch):
    page_bytes = b'''<html><head><meta name="description" content="Replay a pinned return." /></head>
      <main><h1>T4 Statement</h1><a href="https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t4/t4-fill-26e.pdf">2026 - Fillable PDF</a></main></html>'''
    pdf = tmp_path / "t4.pdf"
    _write_fixture_pdf(
        pdf, text=[(48, 48, "T4 Statement of Remuneration Paid"),
                  (48, 100, "Taxable amount")],
        rectangles=[(250, 85, 330, 109)],
    )

    landing_url = "https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t4.html"
    pdf_url = "https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t4/t4-fill-26e.pdf"
    landing_hash = hashlib.sha256(page_bytes).hexdigest()
    pdf_hash = hashlib.sha256(pdf.read_bytes()).hexdigest()
    artifacts = tmp_path / "artifacts"
    (artifacts / "html").mkdir(parents=True)
    (artifacts / "pdf").mkdir(parents=True)
    (artifacts / "html" / f"{landing_hash}.html").write_bytes(page_bytes)
    (artifacts / "pdf" / f"{pdf_hash}.pdf").write_bytes(pdf.read_bytes())

    index_snapshot = tmp_path / "index-en.html"
    index_snapshot.write_text(f'''<table><thead><tr><th>Number</th><th>Title</th><th>Last update</th></tr></thead>
      <tbody><tr><td><a href="{landing_url}">T4</a></td>
      <td>T4 Statement of Remuneration Paid</td><td>2025-01-01</td></tr></tbody></table>''', encoding="utf-8")
    index_hash = hashlib.sha256(index_snapshot.read_bytes()).hexdigest()
    inventory = {"operation": "discover_cra_form_index", "sources": [{
        "language": "en", "url": "https://www.canada.ca/en/revenue-agency/services/forms-publications/forms.html",
        "sha256": index_hash, "artifact_path": str(index_snapshot), "entry_count": 1,
    }], "entries": [{"form_id": "T4", "languages": {"en": {
        "title": "T4 Statement of Remuneration Paid", "landing_url": landing_url,
        "last_updated": "2025-01-01", "listed_status": "listed_candidate",
    }}}]}
    monkeypatch.setattr(module, "fetch_html", lambda *_args, **_kwargs: (index_snapshot.with_name("landing.html"), landing_hash))
    (tmp_path / "landing.html").write_bytes(page_bytes)
    monkeypatch.setattr(module, "fetch_pdf", lambda *_args, **_kwargs: (pdf, pdf_hash))
    database = tmp_path / "catalog.sqlite"
    initial = module.harvest_index_pdfs(inventory, database, artifacts, include_static_layout=True)
    assert initial["status_counts"] == {"intake_complete": 1}
    original_stage_hashes = module.current_intake_stage_hashes
    original_ingest = module.ingest_unclassified_pdf
    original_reused_pdf = module._reused_pdf_path
    with sqlite3.connect(database) as db:
        stage_run_count = db.execute(
            "SELECT count(*) FROM intake_stage_results WHERE sha256=?", (pdf_hash,),
        ).fetchone()[0]
        db.execute(
            "UPDATE intake_discoveries SET landing_evidence_version='cra-landing-evidence-v6',"
            "landing_page_purpose_candidate='Use your preferred screen reader'"
        )
    monkeypatch.setattr(module, "current_intake_stage_hashes", lambda _db: set())
    monkeypatch.setattr(
        module, "ingest_unclassified_pdf",
        lambda *_args, **_kwargs: pytest.fail("landing-only replay must not re-extract the PDF"),
    )
    monkeypatch.setattr(
        module, "_reused_pdf_path",
        lambda *_args, **_kwargs: pytest.fail("landing-only replay must not open an unchanged PDF"),
    )
    evidence_progress = []
    evidence_refresh = module.harvest_index_pdfs(
        inventory, database, artifacts, offline=True, landing_evidence_only=True,
        progress_callback=evidence_progress.append,
    )
    result_schema = json.loads(
        (ROOT / "cra_forms/schemas/harvest-cra-index-result.schema.json").read_text()
    )
    validate_contract(result_schema, evidence_refresh)
    assert evidence_refresh["refresh_scope"] == "landing_evidence_only"
    assert evidence_refresh["status_counts"] == {"intake_complete": 1}
    assert evidence_refresh["coverage"]["pending_refresh"] == 1
    assert evidence_refresh["coverage"]["pdf_stage_pending_refresh"] == 1
    assert evidence_refresh["coverage"]["landing_evidence_current"] == 1
    assert evidence_refresh["coverage"]["landing_evidence_pending"] == 0
    assert evidence_progress == [{
        "phase": "landing_evidence_parsed",
        "completed": 1,
        "total": 1,
        "form_id": "T4",
        "language": "en",
        "status": "intake_complete",
        "status_counts": {"intake_complete": 1},
    }]
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT count(*) FROM intake_stage_results WHERE sha256=?", (pdf_hash,),
        ).fetchone()[0] == stage_run_count
        assert db.execute(
            "SELECT landing_page_purpose_candidate,landing_evidence_version "
            "FROM intake_discoveries WHERE form_id='T4' AND language='en'"
        ).fetchone() == ("Replay a pinned return.", module.LANDING_EVIDENCE_VERSION)
    monkeypatch.setattr(module, "current_intake_stage_hashes", original_stage_hashes)
    monkeypatch.setattr(module, "ingest_unclassified_pdf", original_ingest)
    monkeypatch.setattr(module, "_reused_pdf_path", original_reused_pdf)

    with sqlite3.connect(database) as db:
        digest = pdf_hash
        span = db.execute(
            "SELECT s.page_index,s.span_index FROM intake_text_spans s "
            "WHERE s.sha256=? AND NOT EXISTS (SELECT 1 FROM intake_pdf_rule_candidates r "
            "WHERE r.sha256=s.sha256 AND r.page_index=s.page_index AND r.span_index=s.span_index) "
            "LIMIT 1", (digest,),
        ).fetchone()
        assert span is not None
        db.execute(
            "INSERT INTO intake_pdf_rule_candidates VALUES(?,?,?,?,?,?,?,?,?,?)",
            (digest, span[0], span[1], "replay-rule", "en", "Enter amount on line 1.",
             "form_instruction", "test_fixture", "review_required", "text_only"),
        )
        db.execute(
            "INSERT INTO intake_bilingual_pdf_rule_pairs_v2 VALUES(?,?,?,?,?,?,?,?)",
            (digest, digest, "replay-rule", "replay-rule", "[]",
             "exact_reference_signature_v2", "review_required", "text_only"),
        )
        db.execute(
            "INSERT INTO intake_bilingual_pdf_rule_reviews("
            "review_id,english_sha256,french_sha256,english_candidate_id,french_candidate_id,"
            "decision,reviewer_id,rationale,decision_sha256,logic_status,applicable_to_ingest) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            ("replay-review", digest, digest, "replay-rule", "replay-rule",
             "confirmed_equivalent", "test", "synthetic replay dependency", "d" * 64,
             "text_only", 0),
        )
        db.execute(
            "INSERT INTO intake_field_candidates(sha256,candidate_id,source_kind,source_index,"
            "source_ref,semantic_key_candidate,occurrence_candidate,value_type_candidate,"
            "value_type_method,pdf_binding_status) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (digest, "xfa:replay", "xfa", 0, "form1.Page1.Name", "name", 0,
             "text", "test_fixture", "xfa_template_path"),
        )
        db.execute(
            "INSERT INTO intake_semantic_proposal_sets(proposal_set_id,form_id,edition_id,"
            "english_sha256,french_sha256,review_required,semantic_mapping_created,"
            "applicable_to_ingest,proposal_json_sha256) VALUES(?,?,?,?,?,?,?,?,?)",
            ("replay-proposal", "T4", "T4-test", digest, digest, 1, 0, 0, "e" * 64),
        )
        db.execute(
            "INSERT INTO intake_semantic_proposals VALUES(?,?,?,?,?,?,?,?)",
            ("replay-proposal", "T4:field:name:0:text", "field_key", None,
             "name", 0, "text", "review_required"),
        )
        db.execute(
            "INSERT INTO intake_semantic_proposal_localizations VALUES(?,?,?,?,?,?,?,?,?,?)",
            ("replay-proposal", "T4:field:name:0:text", "en", digest, "xfa:replay",
             "Name", "Enter a name", "[]", "{}", "review_required"),
        )
        db.execute(
            "INSERT INTO intake_bilingual_xfa_pair_runs VALUES(?,?,?,?,?,?,?,?)",
            ("replay-pair-run", "T4", digest, digest, "test_pairing_v1", 1,
             "f" * 64, "2026-01-01T00:00:00Z"),
        )
        db.execute(
            "INSERT INTO intake_bilingual_xfa_pairs VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            ("replay-pair-run", 0, "name", "unique_xfa_path_match_requires_review",
             "same_path", digest, "xfa:replay", digest, "xfa:replay",
             "review_required", 0, "{}"),
        )
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        # The prior release skipped this document when only its discovery row
        # looked stale; the actual PDF extractor version must participate too.
        db.execute("UPDATE intake_discoveries SET extractor_version='5' WHERE form_id='T4' AND language='en'")
        db.execute("UPDATE intake_documents SET extractor_version='5' WHERE sha256=?", (pdf_hash,))

    def unexpected_network(*_args, **_kwargs):
        raise AssertionError("offline harvest must not use the network")

    monkeypatch.setattr(module, "fetch_html", unexpected_network)
    monkeypatch.setattr(module, "fetch_pdf", unexpected_network)
    monkeypatch.setattr(module, "discover_static_layout", unexpected_network)
    replay = module.harvest_index_pdfs(inventory, database, artifacts, include_static_layout=True, offline=True)

    assert replay["offline"] is True
    assert replay["status_counts"] == {"intake_complete": 1}
    assert replay["coverage"]["indexed_form_languages"] == 1
    assert replay["coverage"]["current_intake_complete"] == 1
    assert replay["coverage"]["pending_refresh"] == 0
    assert replay["results"][0]["landing_sha256"] == landing_hash
    assert replay["results"][0]["intake"]["sha256"] == pdf_hash
    assert "static_layout" not in replay["results"][0]["intake"]
    assert intake_coverage_report(database)["index_discovery"][
        "intake_complete_at_current_signature_policy"
    ] == 1
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT status,extractor_version,static_layout_version,landing_sha256,artifact_sha256 "
            "FROM intake_discoveries WHERE form_id='T4' AND language='en'"
        ).fetchone() == (
            "intake_complete", module.INTAKE_EXTRACTOR_VERSION,
            module.STATIC_LAYOUT_EXTRACTOR_VERSION, landing_hash, pdf_hash,
        )
        assert db.execute("SELECT count(*) FROM intake_pages WHERE sha256=?", (pdf_hash,)).fetchone()[0] == 1
        assert db.execute("SELECT count(*) FROM static_layout_runs").fetchone()[0] == 1
        assert db.execute("SELECT count(*) FROM intake_bilingual_pdf_rule_reviews").fetchone()[0] == 0
        assert db.execute("SELECT count(*) FROM intake_bilingual_pdf_rule_pairs_v2").fetchone()[0] == 0
        assert db.execute("SELECT count(*) FROM intake_semantic_proposal_sets").fetchone()[0] == 0
        assert db.execute("SELECT count(*) FROM intake_bilingual_xfa_pair_runs").fetchone()[0] == 0
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        legacy_run_count = db.execute(
            "SELECT count(*) FROM intake_stage_results WHERE sha256=?", (pdf_hash,),
        ).fetchone()[0]
        # A successful legacy intake can have matching extractor/tool versions
        # but no signature assessment. That policy gap alone must queue a
        # hash-pinned offline replay and refresh the stored metadata.
        latest_run_id, legacy_configuration = db.execute(
            "SELECT stage_run_id,configuration_json FROM intake_stage_results "
            "WHERE sha256=? ORDER BY stage_run_id DESC LIMIT 1", (pdf_hash,),
        ).fetchone()
        legacy_configuration = json.loads(legacy_configuration)
        legacy_configuration.pop("signature_policy_version")
        db.execute(
            "UPDATE intake_stage_results SET configuration_json=? WHERE stage_run_id=?",
            (json.dumps(legacy_configuration, sort_keys=True), latest_run_id),
        )
        assert db.execute(
            "SELECT signature_status FROM intake_documents WHERE sha256=?", (pdf_hash,),
        ).fetchone() == ("unsigned",)
    assert intake_coverage_report(database)["index_discovery"][
        "intake_complete_at_current_signature_policy"
    ] == 0
    assert intake_coverage_report(database)["document_coverage"][0][
        "signature_assessment_current"
    ] is False

    signature_refresh = module.harvest_index_pdfs(
        inventory, database, artifacts, include_static_layout=True, offline=True,
    )
    assert signature_refresh["requested"] == 1
    assert signature_refresh["status_counts"] == {"intake_complete": 1}
    assert "reused_existing_intake" not in signature_refresh["results"][0]["intake"]
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT count(*) FROM intake_stage_results WHERE sha256=?", (pdf_hash,),
        ).fetchone()[0] == legacy_run_count + 1
        assert json.loads(db.execute(
            "SELECT configuration_json FROM intake_stage_results "
            "WHERE sha256=? ORDER BY stage_run_id DESC LIMIT 1", (pdf_hash,),
        ).fetchone()[0])["signature_policy_version"] == SIGNATURE_POLICY_VERSION
        run_count = db.execute(
            "SELECT count(*) FROM intake_stage_results WHERE sha256=?", (pdf_hash,),
        ).fetchone()[0]
    assert intake_coverage_report(database)["index_discovery"][
        "intake_complete_at_current_signature_policy"
    ] == 1
    assert intake_coverage_report(database)["document_coverage"][0][
        "signature_assessment_current"
    ] is True
    with sqlite3.connect(database) as db:
        latest = db.execute(
            "SELECT stage_run_id,configuration_json FROM intake_stage_results "
            "WHERE sha256=? ORDER BY stage_run_id DESC LIMIT 1", (pdf_hash,),
        ).fetchone()
        stale_configuration = json.loads(latest[1])
        stale_configuration["tool_versions"]["pypdf"] = "0.0-test-stale"
        db.execute(
            "UPDATE intake_stage_results SET configuration_json=? WHERE stage_run_id=?",
            (json.dumps(stale_configuration, sort_keys=True), latest[0]),
        )

    tool_refresh = module.harvest_index_pdfs(
        inventory, database, artifacts, include_static_layout=True, offline=True,
    )
    assert tool_refresh["requested"] == 1
    assert tool_refresh["status_counts"] == {"intake_complete": 1}
    assert "reused_existing_intake" not in tool_refresh["results"][0]["intake"]
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT count(*) FROM intake_stage_results WHERE sha256=?", (pdf_hash,),
        ).fetchone()[0] == run_count + 1
        latest_configuration = json.loads(db.execute(
            "SELECT configuration_json FROM intake_stage_results "
            "WHERE sha256=? ORDER BY stage_run_id DESC LIMIT 1", (pdf_hash,),
        ).fetchone()[0])
        assert latest_configuration["tool_versions"] == _intake_tool_versions()

        latest_run = db.execute(
            "SELECT stage_run_id,configuration_json FROM intake_stage_results "
            "WHERE sha256=? ORDER BY stage_run_id DESC LIMIT 1", (pdf_hash,),
        ).fetchone()
        stale_configuration = json.loads(latest_run[1])
        stale_configuration["extractor_version"] = "35"
        db.execute(
            "UPDATE intake_stage_results SET extractor_version='35',configuration_json=? "
            "WHERE stage_run_id=?",
            (json.dumps(stale_configuration, sort_keys=True), latest_run[0]),
        )

    extractor_refresh = module.harvest_index_pdfs(
        inventory, database, artifacts, include_static_layout=True, offline=True,
    )
    assert extractor_refresh["requested"] == 1
    assert extractor_refresh["status_counts"] == {"intake_complete": 1}
    assert "reused_existing_intake" not in extractor_refresh["results"][0]["intake"]
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT count(*) FROM intake_stage_results WHERE sha256=?", (pdf_hash,),
        ).fetchone()[0] == run_count + 2
        latest_version, latest_configuration = db.execute(
            "SELECT extractor_version,configuration_json FROM intake_stage_results "
            "WHERE sha256=? ORDER BY stage_run_id DESC LIMIT 1", (pdf_hash,),
        ).fetchone()
        assert latest_version == module.INTAKE_EXTRACTOR_VERSION
        assert json.loads(latest_configuration)["extractor_version"] == module.INTAKE_EXTRACTOR_VERSION

        # An old ambiguous row without a selected PDF cannot be re-evaluated
        # offline. Defer it instead of overwriting its evidence with a generic
        # discovery_failed state or blocking later hash-pinned entries.
        db.execute(
            "UPDATE intake_discoveries SET status='ambiguous_pdf_candidates',pdf_url=NULL,"
            "artifact_sha256=NULL,pdf_selection_version='legacy' WHERE form_id='T4' AND language='en'"
        )

    deferred = module.harvest_index_pdfs(
        inventory, database, artifacts, include_static_layout=True, offline=True,
    )
    assert deferred["requested"] == 0
    assert deferred["deferred_offline_unpinned"] == 1
    assert deferred["coverage"]["pending_refresh"] == 1
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT status,pdf_selection_version,pdf_url,artifact_sha256 FROM intake_discoveries "
            "WHERE form_id='T4' AND language='en'"
        ).fetchone() == ("ambiguous_pdf_candidates", "legacy", None, None)


def test_online_batches_prioritize_never_seen_forms_over_extractor_refreshes(tmp_path, monkeypatch):
    pdf = tmp_path / "return.pdf"
    _write_fixture_pdf(pdf, text=[(48, 48, "CRA T4 information return")])
    page_file = tmp_path / "landing.html"
    page_file.write_text('''<main><h1>Current form</h1><p>Return purpose.</p>
      <a href="https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t4/shared-fill-26e.pdf">2026 - Fillable PDF</a>
      </main>''', encoding="utf-8")
    monkeypatch.setattr(module, "fetch_html", lambda *_args, **_kwargs: (page_file, hashlib.sha256(page_file.read_bytes()).hexdigest()))
    monkeypatch.setattr(module, "fetch_pdf", lambda *_args, **_kwargs: (pdf, hashlib.sha256(pdf.read_bytes()).hexdigest()))

    landing_urls = {
        form_id: f"https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/{form_id.lower()}.html"
        for form_id in ("T4", "T5")
    }
    snapshot = tmp_path / "index-en.html"
    rows = "".join(
        f'<tr><td><a href="{url}">{form_id}</a></td><td>{form_id} return</td><td>2025-01-01</td></tr>'
        for form_id, url in landing_urls.items()
    )
    snapshot.write_text(
        "<table><thead><tr><th>Number</th><th>Title</th><th>Last update</th></tr></thead>"
        f"<tbody>{rows}</tbody></table>", encoding="utf-8",
    )
    inventory = {
        "operation": "discover_cra_form_index",
        "sources": [{
            "language": "en", "url": module.INDEX_URLS["en"],
            "sha256": hashlib.sha256(snapshot.read_bytes()).hexdigest(),
            "artifact_path": str(snapshot), "entry_count": 2,
        }],
        "entries": [{"form_id": form_id, "languages": {"en": {
            "title": f"{form_id} return", "landing_url": landing_urls[form_id],
            "last_updated": "2025-01-01", "listed_status": "listed_candidate",
        }}} for form_id in ("T4", "T5")],
    }
    database = tmp_path / "catalog.sqlite"
    result = module.harvest_index_pdfs(
        {**inventory, "entries": inventory["entries"][:1]}, database, tmp_path / "artifacts",
    )
    assert result["status_counts"] == {"intake_complete": 1}
    with sqlite3.connect(database) as db:
        db.execute("UPDATE intake_discoveries SET extractor_version='3' WHERE form_id='T4'")

    next_batch = module.harvest_index_pdfs(
        inventory, database, tmp_path / "artifacts", limit=1,
    )
    assert [row["form_id"] for row in next_batch["results"]] == ["T5"]


@pytest.mark.parametrize("candidate_error", [
    "source response is not a valid PDF",
    "could not fetch official source: 404 Client Error: Not Found",
])
def test_unavailable_newest_pdf_candidate_falls_back_and_persists_rejection(
    tmp_path, monkeypatch, candidate_error,
):
    page_file = tmp_path / "landing.html"
    page_file.write_text('''<main><h1>T4 Statement</h1><p>Return purpose.</p>
      <a href="https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t4/t4-fill-26e.pdf">2026 - Fillable PDF</a>
      <a href="https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t4/t4-fill-25e.pdf">2025 - Fillable PDF</a>
      </main>''', encoding="utf-8")
    pdf = tmp_path / "t4.pdf"
    _write_fixture_pdf(pdf, text=[(48, 48, "T4 Statement of Remuneration Paid")])
    landing_url = "https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t4.html"
    monkeypatch.setattr(
        module, "fetch_html",
        lambda *_args, **_kwargs: (page_file, hashlib.sha256(page_file.read_bytes()).hexdigest()),
    )

    def fake_fetch_pdf(url, *_args, **_kwargs):
        if url.endswith("t4-fill-26e.pdf"):
            raise ValueError(candidate_error)
        return pdf, hashlib.sha256(pdf.read_bytes()).hexdigest()

    monkeypatch.setattr(module, "fetch_pdf", fake_fetch_pdf)
    snapshot = tmp_path / "index-en.html"
    snapshot.write_text(
        "<table><thead><tr><th>Number</th><th>Title</th><th>Last update</th></tr></thead>"
        f"<tbody><tr><td><a href=\"{landing_url}\">T4</a></td>"
        "<td>T4 Statement of Remuneration Paid</td><td>2025-01-01</td></tr></tbody></table>",
        encoding="utf-8",
    )
    inventory = {"operation": "discover_cra_form_index", "sources": [{
        "language": "en", "url": module.INDEX_URLS["en"],
        "sha256": hashlib.sha256(snapshot.read_bytes()).hexdigest(),
        "artifact_path": str(snapshot), "entry_count": 1,
    }], "entries": [{"form_id": "T4", "languages": {"en": {
        "title": "T4 Statement of Remuneration Paid", "landing_url": landing_url,
        "last_updated": "2025-01-01", "listed_status": "listed_candidate",
    }}}]}
    database = tmp_path / "catalog.sqlite"
    result = module.harvest_index_pdfs(inventory, database, tmp_path / "artifacts")

    rejected_url = "https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t4/t4-fill-26e.pdf"
    selected_url = "https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t4/t4-fill-25e.pdf"
    assert result["status_counts"] == {"intake_complete": 1}
    assert result["results"][0]["pdf_url"] == selected_url
    assert result["results"][0]["pdf_candidate_rejections"] == [{
        "url": rejected_url, "reason": candidate_error,
    }]
    with sqlite3.connect(database) as db:
        saved = json.loads(db.execute(
            "SELECT pdf_candidate_rejections_json FROM intake_discoveries WHERE form_id='T4'"
        ).fetchone()[0])
    assert saved == result["results"][0]["pdf_candidate_rejections"]


def test_pdf_ranking_uses_anchor_label_not_sibling_link_context():
    current = {
        "url": "https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t2/t2-fill-26e.pdf",
        "link_text": "2026 - Fillable PDF", "section_heading": "Download and fill out",
        "link_context": "Accessible Fillable PDF previous years 2026 Fillable PDF",
    }
    accessible = {
        "url": "https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t2/t2-fill-10-26e.pdf",
        "link_text": "Accessible Fillable PDF", "section_heading": "Download and fill out",
        "link_context": "Accessible Fillable PDF previous years 2026 Fillable PDF",
    }
    assert module._rank_pdf(current, "T2") > module._rank_pdf(accessible, "T2")
