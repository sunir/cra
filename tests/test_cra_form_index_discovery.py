"""Bilingual CRA forms-by-number inventory stays sourced and replayable."""

import hashlib
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

import jsonschema
import pytest

from cra_forms.index_discovery import INDEX_URLS, discover_cra_form_index, extract_form_index
from cra_forms.schema_validation import validate_contract

ROOT = Path(__file__).parents[1]


def _index(language: str, title: str, archived_title: str) -> str:
    return f"""<!doctype html><html><body><table><thead><tr><th>Number</th><th>Title</th><th>Last update</th></tr></thead>
    <tbody>
    <tr><td><a href="/{'en/revenue-agency/services/forms-publications/forms' if language == 'en' else 'fr/agence-revenu/services/formulaires-publications/formulaires'}/t2203.html">T2203</a></td><td>{title}</td><td>2026-10-01</td></tr>
    <tr><td><a href="/{'en/revenue-agency/services/forms-publications/forms' if language == 'en' else 'fr/agence-revenu/services/formulaires-publications/formulaires'}/t2sch1.html">T2SCH1</a></td><td>{archived_title}</td><td>2025-02-03</td></tr>
    </tbody></table></body></html>"""


def test_extract_form_index_preserves_titles_status_and_official_links():
    html = _index("en", "T2203 current", "ARCHIVED — T2 schedule")
    rows = extract_form_index(
        html,
        INDEX_URLS["en"], "en",
    )
    assert rows == [
        {
            "form_id": "T2203", "title": "T2203 current",
            "landing_url": "https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2203.html",
            "last_updated": "2026-10-01", "listed_status": "listed_candidate",
        },
        {
            "form_id": "T2SCH1", "title": "ARCHIVED — T2 schedule",
            "landing_url": "https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2sch1.html",
            "last_updated": "2025-02-03", "listed_status": "archived_candidate",
        },
    ]
    with pytest.raises(ValueError, match="duplicate identifier"):
        extract_form_index(
            _index("en", "T2203 current", "ARCHIVED — T2 schedule").replace(
                "T2SCH1</a>", "T2203</a>"
            ),
            INDEX_URLS["en"], "en",
        )
    imperative_title = _index("fr", "T2203 courant", "ARCHIVÉE — Annexe T2").replace(
        "</tbody>",
        '<tr><td><a href="/fr/agence-revenu/services/formulaires-publications/formulaires/aut-01x.html">AUT-01X</a></td>'
        "<td>Annuler l'autorisation de votre représentant</td><td>2026-10-01</td></tr></tbody>",
    )
    cancel_action = extract_form_index(imperative_title, INDEX_URLS["fr"], "fr")[-1]
    assert cancel_action["listed_status"] == "listed_candidate"
    cancelled_fr = extract_form_index(
        _index("fr", "T2203 courant", "ANNULÉ Certificat retiré"), INDEX_URLS["fr"], "fr",
    )[1]
    assert cancelled_fr["listed_status"] == "cancelled_candidate"
    with pytest.raises(ValueError, match="no table rows"):
        extract_form_index(html.replace("<th>Number</th>", "<th>Other</th>"), INDEX_URLS["en"], "en")


def test_bilingual_index_cli_replays_hash_pinned_sources_and_validates_schema(tmp_path):
    sources = []
    for language, title, archived in (
        ("en", "T2203 current", "ARCHIVED — T2 schedule"),
        ("fr", "T2203 courant", "ARCHIVÉE — Annexe T2"),
    ):
        content = _index(language, title, archived).encode("utf-8")
        snapshot = tmp_path / f"index-{language}.html"
        snapshot.write_bytes(content)
        sources.append({
            "language": language,
            "url": INDEX_URLS[language],
            "sha256": hashlib.sha256(content).hexdigest(),
            "artifact_path": str(snapshot),
            "acquired_at": date.today().isoformat(),
        })
    snapshot_manifest = tmp_path / "snapshots.json"
    snapshot_manifest.write_text(json.dumps({"sources": sources}), encoding="utf-8")
    output = tmp_path / "inventory.json"
    completed = subprocess.run(
        [sys.executable, "-m", "cra_forms", "discover-cra-form-index", "--offline",
         "--snapshot-manifest", str(snapshot_manifest), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert completed.returncode == 0, completed.stderr
    result = json.loads(completed.stdout)
    schema = json.loads((ROOT / "cra_forms/schemas/cra-form-index-discovery.schema.json").read_text())
    jsonschema.Draft202012Validator.check_schema(schema)
    validate_contract(schema, result)
    jsonschema.validate(result, schema)
    assert json.loads(output.read_text(encoding="utf-8")) == result
    assert result["summary"]["entries_by_language"] == {"en": 2, "fr": 2}
    assert result["summary"]["unique_form_identifiers"] == 2
    assert result["summary"]["bilingual_identifier_matches"] == 2
    t2203 = next(entry for entry in result["entries"] if entry["form_id"] == "T2203")
    assert t2203["languages"]["en"]["title"] == "T2203 current"
    assert t2203["languages"]["fr"]["title"] == "T2203 courant"
    assert result["summary"]["listed_status_by_language"]["fr"]["archived_candidate"] == 1

    malformed = json.loads(json.dumps(result))
    malformed["entries"][0]["languages"]["en"]["landing_url"] = "https://["
    with pytest.raises(jsonschema.exceptions.ValidationError):
        validate_contract(schema, malformed)


def test_index_replay_rejects_modified_snapshot(tmp_path):
    source = _index("en", "T2203 current", "ARCHIVED — T2 schedule").encode()
    snapshot = tmp_path / "en.html"
    snapshot.write_bytes(source)
    manifest = {"sources": [{
        "language": "en", "url": INDEX_URLS["en"], "sha256": hashlib.sha256(source).hexdigest(),
        "artifact_path": str(snapshot),
    }]}
    snapshot.write_bytes(source + b"<!-- changed -->")
    with pytest.raises(ValueError, match="snapshot hash mismatch"):
        discover_cra_form_index(tmp_path, snapshot_manifest=manifest, offline=True)
