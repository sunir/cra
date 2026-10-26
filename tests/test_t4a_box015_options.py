"""Pin bilingual Box 015 labels to official CRA source snapshots."""

import hashlib
import json
from pathlib import Path

import pytest

from cra_forms.ingest import ingest_pdf

ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize(("language", "labels"), [
    ("en", {
        "1": "Not eligible to access any dental care insurance or coverage of dental services of any kind",
        "2": "Payee only",
        "3": "Payee, spouse and dependent children",
        "4": "Payee and their spouse",
        "5": "Payee and their dependent children",
    }),
    ("fr", {
        "1": "Ne peut accéder à aucune assurance de soins dentaires ni à la couverture de tous services dentaire",
        "2": "Bénéficiaire",
        "3": "Bénéficiaire, conjoint et enfants à charge",
        "4": "Bénéficiaire et son conjoint",
        "5": "Bénéficiaire et ses enfants à charge",
    }),
])
def test_t4a_box015_codes_match_hash_pinned_official_guidance(language, labels):
    evidence = json.loads(
        (ROOT / f"specs/evidence/discovery-t4a-box015-{language}.json").read_text()
    )
    seed = evidence["seed"]
    snapshot = ROOT / seed["artifact_path"]
    contents = snapshot.read_bytes()
    assert hashlib.sha256(contents).hexdigest() == seed["sha256"]
    assert seed["url"].startswith("https://www.canada.ca/")
    html = contents.decode("utf-8")
    for code, label in labels.items():
        assert f"<td class=\"text-center\">{code}</td>" in html
        assert label in html


@pytest.mark.parametrize(("language", "suffix", "scope_key", "replacement"), [
    ("en", "e", "semantic_field_count", 39),
    ("fr", "f", "excluded_xfa_paths", ["form1.Page2.ClearData_FR"]),
])
def test_t4a_capability_scope_rejects_drift(
    tmp_path, language, suffix, scope_key, replacement,
):
    pdf = ROOT / f"data/sources/t4a/t4a-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"][scope_key] = replacement

    with pytest.raises(ValueError, match="capability scope|out-of-scope"):
        ingest_pdf(pdf, manifest, tmp_path / f"t4a-scope-drift-{language}.sqlite")
