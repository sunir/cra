"""Backend-neutral page geometry extracted from PDFs.

Form extractors should consume :class:`PageGeometry` instead of depending on a
PDF library's page/character objects. Coordinates are points in a page-relative,
top-left coordinate space. Backend-specific detail is retained as primitive
metadata so extraction changes can be audited without leaking library objects.
"""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from typing import Any, Iterable, Protocol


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
    text: str
    objects: tuple[PageObject, ...]

    def of_kind(self, kind: str) -> tuple[PageObject, ...]:
        return tuple(obj for obj in self.objects if obj.kind == kind)


class PdfGeometryBackend(Protocol):
    name: str
    version: str

    def read(self, pdf_bytes: bytes, page_indices: Iterable[int] | None = None) -> tuple[PageGeometry, ...]: ...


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

    def read(self, pdf_bytes: bytes, page_indices: Iterable[int] | None = None) -> tuple[PageGeometry, ...]:
        import pdfplumber

        pages: list[PageGeometry] = []
        selected = None if page_indices is None else set(page_indices)
        with pdfplumber.open(BytesIO(pdf_bytes)) as pdf:
            for page_index, page in enumerate(pdf.pages):
                if selected is not None and page_index not in selected:
                    continue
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
                        excluded = {"text"}
                        objects.append(PageObject(
                            kind=kind,
                            bbox=bbox,
                            source_order=source_order,
                            text=raw.get("text") if kind == "glyph" else None,
                            metadata=_primitive_metadata(raw, excluded),
                        ))
                for source_order, raw in enumerate(page.extract_words(x_tolerance=1.5, y_tolerance=3)):
                    objects.append(PageObject(
                        kind="word",
                        bbox=Rect(*(float(raw[key]) for key in ("x0", "top", "x1", "bottom"))),
                        source_order=source_order,
                        text=raw["text"],
                        metadata=_primitive_metadata(raw, {"x0", "top", "x1", "bottom", "text"}),
                    ))
                pages.append(PageGeometry(
                    page_index=page_index,
                    width=float(page.width),
                    height=float(page.height),
                    rotation=int(page.rotation or 0),
                    coordinate_space="page_top_left_points",
                    text=page.extract_text() or "",
                    objects=tuple(objects),
                ))
        return tuple(pages)


class PdfiumBackend:
    """PDFium adapter for glyph boxes and graphic object bounds.

    PDFium exposes page text boxes in bottom-left coordinates and graphic
    objects as generic paths. Path internals are not decoded into line/curve
    segments here; use PDFPlumber when that distinction is needed.
    """

    name = "pypdfium2"

    @property
    def version(self) -> str:
        from importlib.metadata import version

        return version("pypdfium2")

    def read(self, pdf_bytes: bytes, page_indices: Iterable[int] | None = None) -> tuple[PageGeometry, ...]:
        import pypdfium2 as pdfium

        pages: list[PageGeometry] = []
        selected = None if page_indices is None else set(page_indices)
        document = pdfium.PdfDocument(pdf_bytes)
        try:
            for page_index in range(len(document)):
                if selected is not None and page_index not in selected:
                    continue
                page = document[page_index]
                try:
                    width, height = map(float, page.get_size())
                    rotation = int(page.get_rotation()) * 90
                    if rotation:
                        raise ValueError("PDFium geometry adapter currently requires unrotated pages")
                    bbox = page.get_bbox()
                    if tuple(map(float, bbox)) != (0.0, 0.0, width, height):
                        raise ValueError("PDFium geometry adapter currently requires an origin-aligned crop box")
                    objects: list[PageObject] = []
                    page_text = ""
                    text_page = page.get_textpage()
                    try:
                        page_text = text_page.get_text_range()
                        for source_order in range(text_page.count_chars()):
                            x0, y0, x1, y1 = map(float, text_page.get_charbox(source_order))
                            text = text_page.get_text_range(source_order, 1)
                            objects.append(PageObject(
                                kind="glyph",
                                bbox=Rect(x0, height - y1, x1, height - y0),
                                source_order=source_order,
                                text=text,
                                metadata=(("backend", self.name),),
                            ))
                    finally:
                        text_page.close()
                    for source_order, raw in enumerate(page.get_objects()):
                        if getattr(raw, "type", None) == 1:  # text object already represented by glyphs
                            continue
                        bounds = raw.get_bounds()
                        if bounds is None:
                            continue
                        x0, y0, x1, y1 = map(float, bounds)
                        objects.append(PageObject(
                            kind="path",
                            bbox=Rect(x0, height - y1, x1, height - y0),
                            source_order=source_order,
                            metadata=(("backend", self.name), ("pdfium_object_type", int(raw.type))),
                        ))
                    pages.append(PageGeometry(
                        page_index=page_index, width=width, height=height, rotation=rotation,
                        coordinate_space="page_top_left_points", text=page_text, objects=tuple(objects),
                    ))
                finally:
                    page.close()
        finally:
            document.close()
        return tuple(pages)


def read_pdf_geometry(
    pdf_bytes: bytes,
    backend: PdfGeometryBackend | None = None,
    *,
    page_indices: Iterable[int] | None = None,
) -> tuple[PageGeometry, ...]:
    """Read PDF pages into the intrinsic geometry model using a replaceable backend."""
    if not isinstance(pdf_bytes, bytes) or not pdf_bytes.startswith(b"%PDF-"):
        raise ValueError("pdf_bytes must contain a PDF document")
    return (backend or PdfPlumberBackend()).read(pdf_bytes, page_indices)
