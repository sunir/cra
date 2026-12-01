"""Backend-neutral page geometry extracted from PDFs.

Form extractors should consume :class:`PageGeometry` instead of depending on a
PDF library's page/character objects. Coordinates are points in a page-relative,
top-left coordinate space. Backend-specific detail is retained as primitive
metadata so extraction changes can be audited without leaking library objects.
"""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from typing import Any, Protocol


@dataclass(frozen=True, slots=True)
class Rect:
    left: float
    top: float
    right: float
    bottom: float

    @property
    def width(self) -> float:
        return self.right - self.left

    @property
    def height(self) -> float:
        return self.bottom - self.top


@dataclass(frozen=True, slots=True)
class PageObject:
    """One text glyph or vector primitive, with its source-local order."""

    kind: str
    bbox: Rect
    source_order: int
    text: str | None = None
    metadata: tuple[tuple[str, Any], ...] = ()

    def values(self) -> dict[str, Any]:
        """Return metadata as a fresh mapping for serializers/consumers."""
        return dict(self.metadata)


@dataclass(frozen=True, slots=True)
class PageGeometry:
    page_index: int
    width: float
    height: float
    rotation: int
    coordinate_space: str
    objects: tuple[PageObject, ...]

    def of_kind(self, kind: str) -> tuple[PageObject, ...]:
        return tuple(obj for obj in self.objects if obj.kind == kind)


class PdfGeometryBackend(Protocol):
    name: str
    version: str

    def read(self, pdf_bytes: bytes) -> tuple[PageGeometry, ...]: ...


def _freeze(value: Any) -> Any:
    """Convert nested PDF primitive data to immutable, serializable values."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, (list, tuple)):
        return tuple(_freeze(item) for item in value)
    if isinstance(value, dict):
        return tuple(sorted((str(key), _freeze(item)) for key, item in value.items()))
    return None


def _primitive_metadata(obj: dict[str, Any], excluded: set[str]) -> tuple[tuple[str, Any], ...]:
    """Keep stable scalar/list metadata, excluding live PDF-library objects."""
    result = []
    for key, value in obj.items():
        if key in excluded or key.startswith("_"):
            continue
        frozen = _freeze(value)
        if frozen is not None:
            result.append((key, frozen))
    return tuple(sorted(result))


class PdfPlumberBackend:
    """pdfplumber adapter; model objects contain no pdfplumber instances."""

    name = "pdfplumber"

    @property
    def version(self) -> str:
        from importlib.metadata import version

        return version("pdfplumber")

    def read(self, pdf_bytes: bytes) -> tuple[PageGeometry, ...]:
        import pdfplumber

        pages: list[PageGeometry] = []
        with pdfplumber.open(BytesIO(pdf_bytes)) as pdf:
            for page_index, page in enumerate(pdf.pages):
                objects: list[PageObject] = []
                # Keep each backend sequence exactly as emitted. Cross-type
                # content-stream order is not reliably exposed by pdfplumber.
                groups = (
                    ("glyph", page.chars), ("line", page.lines),
                    ("rect", page.rects), ("curve", page.curves),
                )
                for kind, source_objects in groups:
                    for source_order, raw in enumerate(source_objects):
                        bbox = Rect(*(float(raw[key]) for key in ("x0", "top", "x1", "bottom")))
                        excluded = {"x0", "top", "x1", "bottom", "text"}
                        objects.append(PageObject(
                            kind=kind,
                            bbox=bbox,
                            source_order=source_order,
                            text=raw.get("text") if kind == "glyph" else None,
                            metadata=_primitive_metadata(raw, excluded),
                        ))
                pages.append(PageGeometry(
                    page_index=page_index,
                    width=float(page.width),
                    height=float(page.height),
                    rotation=int(page.rotation or 0),
                    coordinate_space="page_top_left_points",
                    objects=tuple(objects),
                ))
        return tuple(pages)


def read_pdf_geometry(pdf_bytes: bytes, backend: PdfGeometryBackend | None = None) -> tuple[PageGeometry, ...]:
    """Read PDF pages into the intrinsic geometry model using a replaceable backend."""
    if not isinstance(pdf_bytes, bytes) or not pdf_bytes.startswith(b"%PDF-"):
        raise ValueError("pdf_bytes must contain a PDF document")
    return (backend or PdfPlumberBackend()).read(pdf_bytes)
