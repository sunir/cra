"""Safety checks shared by PDF fill adapters."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from pypdf import PdfReader


class SignedPdfUnsupportedError(ValueError):
    """Raised when filling would invalidate a source PDF signature."""

    def __init__(self, evidence: list[str]) -> None:
        self.signature_evidence = evidence
        super().__init__(
            "signed PDF is unsupported for fill; refusing to invalidate signatures ("
            + ", ".join(evidence) + ")"
        )


def _resolve(value: Any) -> Any:
    getter = getattr(value, "get_object", None)
    return getter() if getter is not None else value


def _is_signature_dictionary(value: Any) -> bool:
    value = _resolve(value)
    if not isinstance(value, Mapping):
        return False
    return "/ByteRange" in value or str(value.get("/Type", "")) in {"/Sig", "/DocTimeStamp"}


def signature_evidence(reader: PdfReader) -> list[str]:
    """Return evidence paths for document signatures and Reader usage rights."""
    try:
        root = _resolve(reader.trailer["/Root"])
        evidence = []
        permissions = _resolve(root.get("/Perms")) if root.get("/Perms") is not None else None
        if isinstance(permissions, Mapping):
            for key in ("/DocMDP", "/UR", "/UR3"):
                # These catalog permission keys are defined as signature
                # references. Presence is sufficient and avoids dereferencing
                # encrypted signature contents just to establish policy.
                if key in permissions:
                    evidence.append(f"catalog /Perms{key}")
        fields = reader.get_fields() or {}
        for field_name, field in fields.items():
            if not isinstance(field, Mapping) or str(field.get("/FT")) != "/Sig":
                continue
            signature = field.get("/V")
            if signature is not None and _is_signature_dictionary(signature):
                evidence.append(f"signature field {field_name}")
        return sorted(set(evidence))
    except Exception as exc:
        raise ValueError("could not verify PDF signatures; refusing to fill") from exc


def signature_status(reader: PdfReader) -> tuple[str, list[str]]:
    """Classify document signatures separately from Reader Extensions signatures."""
    evidence = signature_evidence(reader)
    has_document_signature = any(
        "/Perms/DocMDP" in item or item.startswith("signature field ")
        for item in evidence
    )
    has_reader_extensions = any(
        item in {"catalog /Perms/UR", "catalog /Perms/UR3"}
        for item in evidence
    )
    if has_document_signature and has_reader_extensions:
        return "document_and_reader_extensions_signatures", evidence
    if has_document_signature:
        return "document_signature", evidence
    if has_reader_extensions:
        return "reader_extensions_signature", evidence
    return "unsigned", []


def fill_signature_policy(reader: PdfReader) -> tuple[str, list[str]]:
    status, evidence = signature_status(reader)
    document_signatures = [
        item for item in evidence
        if "/Perms/DocMDP" in item or item.startswith("signature field ")
    ]
    if document_signatures:
        raise SignedPdfUnsupportedError(document_signatures)
    if evidence:
        return "reader_extensions_signature_invalidation_reported", evidence
    return "no_signature_invalidation", []


def ensure_unsigned_reader(reader: PdfReader) -> tuple[str, list[str]]:
    """Compatibility name: reject document signatures and report rights signatures."""
    return fill_signature_policy(reader)


def ensure_unsigned_pdf(pdf_path: str | Path) -> tuple[str, list[str]]:
    try:
        reader = PdfReader(pdf_path, strict=True)
        if reader.is_encrypted and not reader.decrypt(""):
            raise ValueError("PDF is encrypted with a non-empty password")
    except Exception as exc:
        raise ValueError("could not verify PDF signatures; refusing to fill") from exc
    return fill_signature_policy(reader)
