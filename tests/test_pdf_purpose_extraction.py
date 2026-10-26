"""Purpose fallback extracts sourced, localized instructions from schedule PDFs."""

import hashlib
import json
import sqlite3
from pathlib import Path

import pymupdf
import pytest

from cra_forms.catalog import describe_form
from cra_forms.ingest import (
    _pdf_document_purpose_candidate, _pdf_purpose_candidate, ingest_pdf,
)


ROOT = Path(__file__).parents[1]
SOURCES = ROOT / "data/sources/t2-schedules"
INDEXED_SOURCES = ROOT / "data/sources/t2-indexed"


@pytest.mark.parametrize(("form", "edition", "expected_starts"), [
    ("t2sch56", "24", {
        "en": "Use this schedule to calculate Part II.2 tax on repurchases of equity",
        "fr": "Utilisez cette annexe pour calculer l'impôt de la partie II.2",
    }),
    ("t2sch58", "24", {
        "en": "Use this schedule to claim the Canadian journalism labour tax credit",
        "fr": "Utilisez cette annexe pour demander le crédit d'impôt pour la main-d'œuvre journalistique canadienne",
    }),
    ("t2sch67", "22", {
        "en": "Use this schedule to calculate the Canada recovery dividend under Part VI.2",
        "fr": "Utilisez cette annexe pour calculer le dividende pour la relance au Canada",
    }),
    ("t2sch68", "22", {
        "en": "Use this schedule if you are a corporation that is a bank or life insurer group member",
        "fr": "Utilisez cette annexe si vous êtes une société qui est membre d'un groupe de banques",
    }),
    ("t2sch78", "25", {
        "en": "Use this schedule to calculate your carbon capture, utilization, and storage investment tax credit",
        "fr": "Utilisez cette annexe pour calculer votre crédit d'impôt à l'investissement pour le captage",
    }),
])
def test_schedule_pdf_purpose_is_localized_and_source_pinned(tmp_path, form, edition, expected_starts):
    database = tmp_path / f"{form}.sqlite"
    for language, suffix in (("en", "e"), ("fr", "f")):
        pdf = next(SOURCES.glob(f"{form}-fill-{edition}{suffix}.pdf"))
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        assert manifest["purpose"] == ""
        result = ingest_pdf(pdf, manifest, database)
        contract = describe_form(database, manifest["form_id"], language, manifest["edition"])
        purpose = contract["localization"]["purpose"]
        assert purpose.startswith(expected_starts[language])
        assert purpose.endswith((".", ")"))
        assert contract["localization"]["purpose_status"] == "source_text_candidate"
        source = next(row for row in contract["localization_sources"] if row["metadata_key"] == "purpose")
        assert source["source_url"] == manifest["source_url"]
        assert source["source_sha256"] == result["sha256"] == manifest["sha256"]
        assert source["source_text"] == purpose
        assert source["extraction_method"] == "pdf-first-page-purpose-bullet-v1"

        # Reingestion refreshes the same localized assertion without duplicating it.
        ingest_pdf(pdf, manifest, database)
        with sqlite3.connect(database) as db:
            assert db.execute(
                "SELECT count(*) FROM form_localization_sources "
                "WHERE form_id=? AND language=? AND metadata_key='purpose'",
                (manifest["form_id"], language),
            ).fetchone()[0] == 1


def test_pdf_purpose_extractor_requires_a_known_leading_instruction():
    assert _pdf_purpose_candidate("A title\nComplete line 1 below.", "en") is None
    assert _pdf_purpose_candidate("• Use this schedule to file it.\nMore text", "fr") is None
    assert _pdf_purpose_candidate("• Utilisez cette annexe pour remplir.\n• Autre instruction.", "fr") == (
        "Utilisez cette annexe pour remplir."
    )


def test_page_text_purpose_replay_does_not_require_a_local_pdf_path():
    purpose, method = _pdf_document_purpose_candidate(
        None,
        "• Use this schedule to calculate a review-required sample amount.",
        "en",
    )
    assert purpose == "Use this schedule to calculate a review-required sample amount."
    assert method == "pdf-first-page-purpose-bullet-v1"

    assert _pdf_document_purpose_candidate(None, "Ordinary form body", "en") == (None, None)


@pytest.mark.parametrize(("language", "source", "expected"), [
    (
        "en",
        "• You can claim a 15% tax credit if:\n– you are an eligible corporate investor\n• The credit applies to eligible investments.",
        "You can claim a 15% tax credit if: – you are an eligible corporate investor",
    ),
    (
        "fr",
        "• Vous pouvez demander un crédit d'impôt de 15 % si vous remplissez les conditions suivantes :\n– vous êtes un investisseur admissible\n• Le crédit s'applique aux placements admissibles.",
        "Vous pouvez demander un crédit d'impôt de 15 % si vous remplissez les conditions suivantes : – vous êtes un investisseur admissible",
    ),
])
def test_pdf_purpose_extractor_accepts_leading_credit_eligibility_bullets(
    language, source, expected,
):
    assert _pdf_purpose_candidate(source, language) == expected


def test_pdf_purpose_extractor_accepts_standalone_french_schedule_bullet():
    source = (
        "•\nRemplissez cette annexe si vous êtes une société qui demande un crédit :\n"
        "– calculez le crédit remboursable;\n•\nAutre instruction."
    )
    assert _pdf_purpose_candidate(source, "fr") == (
        "Remplissez cette annexe si vous êtes une société qui demande un crédit : "
        "– calculez le crédit remboursable;"
    )


@pytest.mark.parametrize(("language", "source", "expected"), [
    (
        "en",
        "• If the corporation is a partnership member, use this schedule to determine its income inclusion under sections 34.2 and 34.3 of the Income Tax Act. Complete Part 2 separately.",
        "If the corporation is a partnership member, use this schedule to determine its income inclusion under sections 34.2 and 34.3 of the Income Tax Act.",
    ),
    (
        "fr",
        "• Si la société est membre d'une société de personnes, utilisez cette annexe pour déterminer la somme à inclure au revenu selon les articles 34.2 et 34.3 de la Loi de l'impôt sur le revenu. Remplissez la section 2.",
        "Si la société est membre d'une société de personnes, utilisez cette annexe pour déterminer la somme à inclure au revenu selon les articles 34.2 et 34.3 de la Loi de l'impôt sur le revenu.",
    ),
    (
        "en",
        "• Complete this schedule if your principal business is shipbuilding and you paid eligible wages.",
        "Complete this schedule if your principal business is shipbuilding and you paid eligible wages.",
    ),
    (
        "en",
        "For use by corporations with more than one certificate number for this credit.",
        "For use by corporations with more than one certificate number for this credit.",
    ),
    (
        "fr",
        "À l'usage des sociétés qui ont plus d'un numéro de certificat pour ce crédit.",
        "À l'usage des sociétés qui ont plus d'un numéro de certificat pour ce crédit.",
    ),
])
def test_pdf_purpose_extractor_accepts_conditional_and_continuation_instructions(
    language, source, expected,
):
    assert _pdf_purpose_candidate(source, language) == expected


def test_all_pinned_t2_indexed_pdfs_have_hash_verified_purpose_coverage():
    manifests = list(INDEXED_SOURCES.glob("*/**/*.manifest.json"))
    assert len(manifests) == 218
    forms = {}
    unresolved = []
    recovered_methods = {}
    for manifest_path in manifests:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        language = manifest["language"]
        form_id = manifest["form_id"]
        pdf_path = manifest_path.with_suffix("").with_suffix(".pdf")
        assert hashlib.sha256(pdf_path.read_bytes()).hexdigest() == manifest["sha256"]
        with pymupdf.open(pdf_path) as document:
            page_text = document[0].get_text("text")
        pdf_purpose, method = _pdf_document_purpose_candidate(pdf_path, page_text, language)
        purpose = manifest.get("purpose") or pdf_purpose
        if not purpose:
            unresolved.append((form_id, language))
        elif not manifest.get("purpose"):
            recovered_methods[(form_id, language)] = method
        forms.setdefault(form_id, set()).add(language)

    assert len(forms) == 109
    assert all(languages == {"en", "fr"} for languages in forms.values())
    assert unresolved == []
    assert recovered_methods[("T2SCH75", "en")] == "pdf-xfa-template-purpose-instruction-v1"


def test_t2sch360_french_pdf_purpose_fallback_reads_standalone_bullet():
    pdf = next((ROOT / "data/sources/t2-indexed/T2SCH360/fr").glob("*.pdf"))
    with pymupdf.open(pdf) as document:
        candidate = _pdf_purpose_candidate(document[0].get_text("text"), "fr")

    assert candidate
    assert candidate.startswith(
        "Remplissez cette annexe si vous êtes une société ayant un établissement stable"
    )
    assert "calculer une récupération du crédit d'impôt" in candidate


@pytest.mark.parametrize(("language", "expected"), [
    ("en", "To claim the Yukon business carbon price rebate, file a completed copy of this schedule with your T2 Corporation Income Tax Return."),
    ("fr", "Pour demander le remboursement du prix du carbone aux entrepreneurs du Yukon, joignez une copie remplie de cette annexe à votre T2 – Déclaration de revenus des sociétés."),
])
def test_t2sch444_claim_and_file_bullet_is_a_sourced_purpose_candidate(language, expected):
    source = json.loads((ROOT / "data/sources/t2-indexed/T2SCH444/source.json").read_text())
    pdf = ROOT / source["languages"][language]["pdf_path"]
    with pymupdf.open(pdf) as document:
        page_text = document[0].get_text("text")

    candidate = _pdf_purpose_candidate(page_text, language)

    assert candidate == expected


def test_t2_schedule525_purpose_and_pdf_provenance_survive_catalog_ingestion(tmp_path):
    database = tmp_path / "t2sch525.sqlite"
    for language in ("en", "fr"):
        source_dir = ROOT / "data/sources/t2-indexed/T2SCH525" / language
        manifest_path = next(source_dir.glob("*.manifest.json"))
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        pdf = manifest_path.with_suffix("").with_suffix(".pdf")
        expected_source = next(
            row for row in manifest["localization_sources"]
            if row["metadata_key"] == "purpose"
        )

        result = ingest_pdf(pdf, manifest, database)
        contract = describe_form(database, manifest["form_id"], language, manifest["edition"])
        purpose = contract["localization"]["purpose"]
        source = next(
            row for row in contract["localization_sources"]
            if row["metadata_key"] == "purpose"
        )

        assert purpose == manifest["purpose"]
        assert contract["localization"]["purpose_status"] == "source_text_candidate"
        assert source["source_url"] == expected_source["source_url"]
        assert source["source_sha256"] == result["sha256"] == manifest["sha256"]
        assert source["source_text"] == purpose
        assert source["extraction_method"] == "pdf-first-page-purpose-bullet-v1"

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
