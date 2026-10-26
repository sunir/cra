"""Localized purpose candidates must point to hash-pinned CRA evidence."""

import hashlib
import json
from html.parser import HTMLParser
from pathlib import Path

import pytest

from cra_forms.ingest import _validated_manifest


ROOT = Path(__file__).parents[1]


class _Paragraphs(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.active = False
        self.parts = []
        self.paragraphs = []

    def handle_starttag(self, tag, attrs):
        if tag == "p":
            self.active = True
            self.parts = []

    def handle_endtag(self, tag):
        if tag == "p" and self.active:
            self.active = False
            self.paragraphs.append(" ".join("".join(self.parts).split()))

    def handle_data(self, data):
        if self.active:
            self.parts.append(data)


@pytest.mark.parametrize(
    ("form_id", "manifest_path", "evidence_kind", "evidence_path", "language"),
    [
        ("5006-R", f"data/sources/t1-ontario/5006-r-fill-25{suffix}.manifest.json",
         "crawl", f"specs/evidence/discovery-t1-on-crawl-{language}.json", language)
        for language, suffix in (("en", "e"), ("fr", "f"))
    ]
    + [
        ("T2", f"data/sources/t2/t2-fill-26{suffix}.manifest.json",
         "discovery", f"specs/evidence/discovery-t2-{language}.json", language)
        for language, suffix in (("en", "e"), ("fr", "f"))
    ]
    + [
        ("T2SCH100", f"data/sources/t2-schedules/t2sch100-fill-20{suffix}.manifest.json",
         "schedule_inventory", "specs/evidence/discovery-t2-schedules.json", language)
        for language, suffix in (("en", "e"), ("fr", "f"))
    ]
    + [
        (form_id, f"data/sources/{form_id.lower()}/{form_id.lower()}-fill-25{suffix}.manifest.json",
         "landing_html", html_name, language)
        for form_id, pages in (
            ("T4", {
                "en": "4051b5dd94bedc0d7c369b02df42bd4543a50d1f4368372430bf004a88c562a6.html",
                "fr": "e7ddd0f7c71bdb9404cf608af45651b9367daabb98dd1f3c2b6a1c8707f00e58.html",
            }),
            ("T4A", {
                "en": "4f60f969560ff95d4390096e694368864a9338cce2a142e8ca62f65eb00de890.html",
                "fr": "cac81a75ec2be2b101b666cf383087c6ad9f2a4782f4d25cebfc05eb8a4a6a11.html",
            }),
        )
        for language, suffix in (("en", "e"), ("fr", "f"))
        for html_name in [f"data/sources/discovery/html/{pages[language]}"]
    ],
)
def test_purpose_manifest_has_hash_pinned_source(
    form_id, manifest_path, evidence_kind, evidence_path, language,
):
    manifest = json.loads((ROOT / manifest_path).read_text(encoding="utf-8"))
    assert manifest["form_id"] == form_id
    assert manifest["language"] == language
    assert manifest["purpose_status"] == "source_text_candidate"
    assert manifest["purpose"].strip()

    sources = [
        source for source in manifest["localization_sources"]
        if source["metadata_key"] == "purpose"
    ]
    assert len(sources) == 1
    source = sources[0]
    assert source["source_text"] == manifest["purpose"]
    assert source["source_url"] == manifest["landing_url"]
    assert source["extraction_method"] == "landing-page-purpose-v1"
    source_bytes = (ROOT / source["artifact_path"]).read_bytes()
    assert hashlib.sha256(source_bytes).hexdigest() == source["source_sha256"]

    if evidence_kind == "landing_html":
        page = None
    else:
        evidence = json.loads((ROOT / evidence_path).read_text(encoding="utf-8"))
    if evidence_kind == "crawl":
        page = next(
            item["discovery"] for item in evidence["pages"]
            if item.get("discovery", {}).get("seed", {}).get("form_id") == form_id
        )
    elif evidence_kind == "discovery":
        page = evidence
    elif evidence_kind == "schedule_inventory":
        schedule = next(item for item in evidence["schedules"] if item["form_id"] == form_id)
        page = schedule["languages"][language]["landing_page"]
    if page is not None:
        assert source["source_url"] == page["seed"]["url"]
        assert source["source_sha256"] == page["seed"]["sha256"]
        assert source["source_text"] == page["page_metadata"]["purpose_candidate"]
    else:
        paragraphs = _Paragraphs()
        paragraphs.feed(source_bytes.decode("utf-8"))
        assert source["source_text"] in paragraphs.paragraphs

    _validated_manifest(manifest)
