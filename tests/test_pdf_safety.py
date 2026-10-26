from __future__ import annotations

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from cra_forms.__main__ import _emit_error, _error_code
from cra_forms.ingest import ingest_pdf
from cra_forms.pdf_safety import (
    SignedPdfUnsupportedError, ensure_unsigned_pdf, ensure_unsigned_reader,
    signature_evidence,
)
from cra_forms.runtime import fill_form


ROOT = Path(__file__).parents[1]


class _FakeReader:
    def __init__(self, fields):
        self.trailer = {"/Root": {}}
        self._fields = fields

    def get_fields(self):
        return self._fields


def test_signature_detector_ignores_empty_signature_placeholder_and_finds_byte_range():
    empty = _FakeReader({"Signature": {"/FT": "/Sig", "/V": None}})
    assert signature_evidence(empty) == []

    signed = _FakeReader({"Signature": {
        "/FT": "/Sig",
        "/V": {"/Type": "/Sig", "/ByteRange": [0, 100, 200, 50]},
    }})
    assert signature_evidence(signed) == ["signature field Signature"]
    with pytest.raises(SignedPdfUnsupportedError, match="refusing to invalidate signatures"):
        ensure_unsigned_reader(signed)

    certified = _FakeReader({})
    certified.trailer["/Root"]["/Perms"] = {"/DocMDP": object()}
    assert signature_evidence(certified) == ["catalog /Perms/DocMDP"]
    with pytest.raises(SignedPdfUnsupportedError, match="DocMDP"):
        ensure_unsigned_reader(certified)


def test_reader_extensions_signature_is_reported_as_invalidation_policy():
    policy, evidence = ensure_unsigned_pdf(ROOT / "data/sources/t2/t2-fill-26e.pdf")
    assert policy == "reader_extensions_signature_invalidation_reported"
    assert evidence == ["catalog /Perms/UR3"]

    policy, evidence = ensure_unsigned_pdf(ROOT / "data/sources/t1-national/5000-r-25e.pdf")
    assert policy == "no_signature_invalidation"
    assert evidence == []


def test_signed_pdf_error_is_machine_readable(capsys):
    error = SignedPdfUnsupportedError(["signature field OfficerSignature"])
    assert _error_code(error) == "SIGNED_PDF_UNSUPPORTED"
    _emit_error(error, "fill")
    contract = json.loads(capsys.readouterr().err)
    schema_path = ROOT / "specs/schemas/command-error.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(contract)
    assert contract["error"]["capability_status"] == "signed_pdf_unsupported"
    assert contract["error"]["signature_evidence"] == ["signature field OfficerSignature"]


def test_fill_rejects_signed_source_before_creating_output(tmp_path, monkeypatch):
    import cra_forms.runtime as runtime

    source = ROOT / "data/sources/t2/t2-fill-26e.pdf"
    manifest = json.loads(source.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / "catalog.sqlite"
    ingest_pdf(source, manifest, database)
    field_id = f"T2:{manifest['edition']}:line:011:0:text"
    output = tmp_path / "must-not-exist.pdf"

    def reject_signed(_reader):
        raise SignedPdfUnsupportedError(["signature field SyntheticSignature"])

    monkeypatch.setattr(runtime, "ensure_unsigned_reader", reject_signed)
    with pytest.raises(SignedPdfUnsupportedError, match="signed PDF is unsupported"):
        fill_form(source, {field_id: "Example Street"}, output, database,
                  "T2", manifest["edition"], "en")
    assert not output.exists()
    assert not list(tmp_path.glob(".*.tmp"))
