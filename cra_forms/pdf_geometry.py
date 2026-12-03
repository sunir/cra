"""Backend-neutral page geometry extracted from PDFs.

Form extractors should consume :class:`PageGeometry` instead of depending on a
PDF library's page/character objects. Coordinates are points in a page-relative,
top-left coordinate space. Backend-specific detail is retained as primitive
metadata so extraction changes can be audited without leaking library objects.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from io import BytesIO
import re
from typing import Any, Iterable, Iterator, Literal, Protocol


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

    def find_word_pattern(self, pattern: str, *, flags: int = 0, y_tolerance: float = 3.0) -> tuple[Rect, ...]:
        """Find regex matches in visual word rows and return their union boxes.

        Matching is performed on intrinsic positioned words, so callers do not
        need a backend-specific page search API. Matches never span visual rows.
        """
        expression = re.compile(pattern, flags)
        matches: list[Rect] = []
        for row in self.word_rows(y_tolerance=y_tolerance):
            text_parts: list[str] = []
            spans: list[tuple[int, int, PageObject]] = []
            offset = 0
            for index, word in enumerate(row):
                if index:
                    text_parts.append(" ")
                    offset += 1
                value = word.text or ""
                start = offset
                text_parts.append(value)
                offset += len(value)
                spans.append((start, offset, word))
            line = "".join(text_parts)
            for match in expression.finditer(line):
                selected = [word for start, end, word in spans
                            if start < match.end() and end > match.start()]
                if selected:
                    matches.append(Rect(
                        min(word.bbox.left for word in selected),
                        min(word.bbox.top for word in selected),
                        max(word.bbox.right for word in selected),
                        max(word.bbox.bottom for word in selected),
                    ))
        return tuple(matches)

    def of_kind(self, kind: str) -> tuple[PageObject, ...]:
        return tuple(obj for obj in self.objects if obj.kind == kind)

    def text_in_rect(self, rect: Rect, *, y_tolerance: float = 2.0) -> str:
        """Return positioned words intersecting a page-space rectangle.

        The result uses the model's visual row order and top-left page-point
        coordinates, independent of the PDF backend's native page objects.
        A word is included when its bounding box has positive-area overlap with
        ``rect``.
        """
        lines: list[str] = []
        for row in self.word_rows(y_tolerance=y_tolerance):
            selected = [word for word in row if (
                word.bbox.left < rect.right and word.bbox.right > rect.left
                and word.bbox.top < rect.bottom and word.bbox.bottom > rect.top
            )]
            if selected:
                lines.append(" ".join(word.text or "" for word in selected))
        return "\n".join(lines)

    def contains_text(self, phrase: str, *, flexible_whitespace: bool = False) -> bool:
        """Check literal source text, optionally tolerating omitted word spaces.

        Some PDF text operators position adjacent words separately but omit a
        space character. Flexible mode allows zero or more whitespace
        characters only at the phrase's existing whitespace boundaries; all
        letters, digits, and punctuation must still match in order.
        """
        if not flexible_whitespace:
            return phrase in self.text
        parts = phrase.split()
        if not parts:
            return True
        return re.search(r"\s*".join(re.escape(part) for part in parts), self.text) is not None

    def word_rows(self, *, y_tolerance: float = 2.0) -> tuple[tuple[PageObject, ...], ...]:
        """Group positioned words into visual rows, independent of backend order."""
        rows: list[list[PageObject]] = []
        for word in sorted(self.of_kind("word"), key=lambda item: (item.bbox.top, item.bbox.left)):
            row = next((candidate for candidate in rows
                        if abs(word.bbox.top - sum(item.bbox.top for item in candidate) / len(candidate))
                        <= y_tolerance), None)
            if row is None:
                rows.append([word])
            else:
                row.append(word)
        return tuple(tuple(sorted(row, key=lambda item: (item.bbox.left, item.source_order)))
                     for row in rows)

    def axis_aligned_segments(
        self, *, tolerance: float = 0.1,
    ) -> tuple[tuple[tuple[float, float, float], ...], tuple[tuple[float, float, float], ...]]:
        """Return horizontal (y,x0,x1) and vertical (x,y0,y1) path segments."""
        horizontal: list[tuple[float, float, float]] = []
        vertical: list[tuple[float, float, float]] = []

        def add(a: tuple[float, float], b: tuple[float, float]) -> None:
            x0, y0 = a
            x1, y1 = b
            if abs(y0 - y1) < tolerance:
                horizontal.append((float(y0), *sorted((float(x0), float(x1)))))
            elif abs(x0 - x1) < tolerance:
                vertical.append((float(x0), *sorted((float(y0), float(y1)))))

        for obj in self.objects:
            values = obj.values()
            if obj.kind == "line":
                add((float(values["x0"]), float(values["top"])),
                    (float(values["x1"]), float(values["bottom"])))
            elif obj.kind == "rect":
                x0, y0, x1, y1 = (float(values[k]) for k in ("x0", "top", "x1", "bottom"))
                add((x0, y0), (x1, y0))
                add((x1, y0), (x1, y1))
                add((x1, y1), (x0, y1))
                add((x0, y1), (x0, y0))
            elif obj.kind == "curve":
                path = values.get("path", ())
                first: tuple[float, float] | None = None
                current: tuple[float, float] | None = None
                for command in path:
                    op = command[0]
                    if op == "h":
                        if current is not None and first is not None:
                            add(current, first)
                        current = first
                    elif op == "m" and len(command) > 1:
                        current = first = tuple(map(float, command[1]))
                    elif op == "l" and len(command) > 1:
                        point = tuple(map(float, command[1]))
                        if current is not None:
                            add(current, point)
                        current = point
                    elif op == "c" and len(command) > 1:
                        # Preserve the endpoint for following straight segments;
                        # cubic control points are not axis-aligned edges.
                        endpoint = tuple(map(float, command[-1]))
                        current = endpoint
        return tuple(horizontal), tuple(vertical)

    def closed_axis_aligned_rectangles(self, *, tolerance: float = 0.1) -> tuple[Rect, ...]:
        """Return rectangles normalized from rect objects and closed vector paths."""
        rectangles = [obj.bbox for obj in self.of_kind("rect")]
        for obj in self.of_kind("curve"):
            path = dict(obj.metadata).get("path", ())
            points: list[tuple[float, float]] = []
            for operator, value in path:
                if operator == "m":
                    points = [tuple(map(float, value))]
                elif operator == "l" and points:
                    points.append(tuple(map(float, value)))
                elif operator == "h" and len(points) >= 4:
                    polygon = points[:-1] if all(
                        abs(a - c) <= tolerance and abs(b - d) <= tolerance
                        for (a, b), (c, d) in zip(points[0:1], points[-1:])
                    ) else points
                    xs = sorted({point[0] for point in polygon})
                    ys = sorted({point[1] for point in polygon})
                    if (len(xs) == 2 and len(ys) == 2
                            and all(abs(x1 - x0) <= tolerance or abs(y1 - y0) <= tolerance
                                    for (x0, y0), (x1, y1) in zip(
                                        polygon, (*polygon[1:], polygon[0]),
                                    ))):
                        rectangles.append(Rect(xs[0], ys[0], xs[1], ys[1]))
                    points = []
        return tuple(rectangles)


class PdfGeometryBackend(Protocol):
    name: str
    version: str

    def read(self, pdf_bytes: bytes, page_indices: Iterable[int] | None = None) -> tuple[PageGeometry, ...]: ...


_active_backend: ContextVar[PdfGeometryBackend | None] = ContextVar(
    "cra_pdf_geometry_backend", default=None,
)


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


def _group_glyph_words(glyphs: list[PageObject], *, x_tolerance: float = 1.5, y_tolerance: float = 5.0) -> list[PageObject]:
    """Build positioned words from glyph boxes using the model's stable policy."""
    lines: list[list[PageObject]] = []
    # PDFium reports CR/LF and some spaces as zero-area glyphs at the end of
    # the preceding text run. Their x positions can sort between visible
    # characters and incorrectly split a single word (for example, "11").
    word_glyphs = [
        glyph for glyph in glyphs
        if glyph.text not in {"\r", "\n"}
        and not (glyph.text.isspace() and glyph.bbox.width == 0 and glyph.bbox.height == 0)
    ]
    for glyph in sorted(word_glyphs, key=lambda item: (item.bbox.top, item.bbox.left, item.source_order)):
        if not glyph.text:
            continue
        line = next((candidate for candidate in lines
                     if abs(glyph.bbox.bottom - sum(g.bbox.bottom for g in candidate) / len(candidate)) <= y_tolerance), None)
        if line is None:
            lines.append([glyph])
        else:
            line.append(glyph)

    words: list[PageObject] = []
    for line in lines:
        current: list[PageObject] = []
        for glyph in sorted(line, key=lambda item: (item.bbox.left, item.source_order)):
            gap = glyph.bbox.left - current[-1].bbox.right if current else 0.0
            # Some PDFs contain an unmapped CID glyph before a printed row
            # number. PDFium may substitute a bullet for that glyph, while
            # pdfplumber keeps it separate; don't absorb the bullet into the
            # numeric anchor token.
            if current and (
                gap > x_tolerance
                or (glyph.text or "").isspace()
                or glyph.text == "•"
                or current[-1].text == "•"
            ):
                words.append(_word_from_glyphs(current, len(words)))
                current = []
            if glyph.text and not glyph.text.isspace():
                current.append(glyph)
        if current:
            words.append(_word_from_glyphs(current, len(words)))
    return words


def _word_from_glyphs(glyphs: list[PageObject], source_order: int) -> PageObject:
    return PageObject(
        kind="word",
        bbox=Rect(min(g.bbox.left for g in glyphs), min(g.bbox.top for g in glyphs),
                  max(g.bbox.right for g in glyphs), max(g.bbox.bottom for g in glyphs)),
        source_order=source_order,
        text="".join(g.text or "" for g in glyphs),
        metadata=(("grouping_policy", "glyph-gap-v1"),),
    )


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
                page_chars = page.chars
                glyph_line_positions = {
                    id(char): (line_index, char_index)
                    for line_index, line in enumerate(page.extract_text_lines(return_chars=True))
                    for char_index, char in enumerate(line.get("chars", []))
                }
                # Keep each backend sequence exactly as emitted. Cross-type
                # content-stream order is not reliably exposed by pdfplumber.
                groups = (
                    ("glyph", page_chars), ("line", page.lines),
                    ("rect", page.rects), ("curve", page.curves),
                    ("image", page.images),
                )
                for kind, source_objects in groups:
                    for source_order, raw in enumerate(source_objects):
                        bbox = Rect(*(float(raw[key]) for key in ("x0", "top", "x1", "bottom")))
                        excluded = {"text"}
                        metadata = _primitive_metadata(raw, excluded)
                        if kind == "glyph":
                            line_position = glyph_line_positions.get(id(raw))
                            if line_position is not None:
                                metadata = (*metadata, ("line_index", line_position[0]),
                                            ("line_char_index", line_position[1]))
                        objects.append(PageObject(
                            kind=kind,
                            bbox=bbox,
                            source_order=source_order,
                            text=raw.get("text") if kind == "glyph" else None,
                            metadata=metadata,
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
    segments here; use PDFPlumber when that distinction is needed. ``text_source``
    selects which permissively licensed engine supplies the page-level text
    stream; positioned glyphs and vectors always come from PDFium.
    """

    def __init__(self, *, text_source: Literal["pdfium", "pypdf"] = "pdfium") -> None:
        if text_source not in {"pdfium", "pypdf"}:
            raise ValueError("text_source must be 'pdfium' or 'pypdf'")
        self.text_source = text_source

    @property
    def name(self) -> str:
        return "pypdfium2" if self.text_source == "pdfium" else "pypdfium2+pypdf-text"

    @property
    def version(self) -> str:
        from importlib.metadata import version

        pdfium_version = version("pypdfium2")
        if self.text_source == "pdfium":
            return pdfium_version
        return f"pypdfium2={pdfium_version}; pypdf={version('pypdf')}"

    def read(self, pdf_bytes: bytes, page_indices: Iterable[int] | None = None) -> tuple[PageGeometry, ...]:
        import pypdfium2 as pdfium
        from pypdf import PdfReader

        pages: list[PageGeometry] = []
        selected = None if page_indices is None else set(page_indices)
        pdf_pages = PdfReader(BytesIO(pdf_bytes), strict=True).pages
        document = pdfium.PdfDocument(pdf_bytes)
        try:
            for page_index in range(len(document)):
                if selected is not None and page_index not in selected:
                    continue
                page = document[page_index]
                try:
                    media_box = pdf_pages[page_index].mediabox
                    crop_box = pdf_pages[page_index].cropbox
                    media_left, media_bottom, media_right, media_top = map(float, media_box)
                    crop_left, crop_bottom, crop_right, crop_top = map(float, crop_box)
                    width, height = media_right - media_left, media_top - media_bottom
                    crop_width, crop_height = crop_right - crop_left, crop_top - crop_bottom
                    pdfium_width, pdfium_height = map(float, page.get_size())
                    rotation = int(page.get_rotation()) * 90
                    declared_rotation = int(pdf_pages[page_index].get("/Rotate", 0) or 0) % 360
                    if rotation or declared_rotation:
                        raise ValueError("PDFium geometry adapter currently requires unrotated pages")
                    bbox = tuple(map(float, page.get_bbox()))
                    if (abs(pdfium_width - crop_width) > 0.01
                            or abs(pdfium_height - crop_height) > 0.01
                            or any(abs(actual - expected) > 0.01 for actual, expected in zip(
                                bbox, (crop_left, crop_bottom, crop_right, crop_top), strict=True,
                            ))):
                        raise ValueError("PDFium page geometry disagrees with the PDF CropBox")
                    objects: list[PageObject] = []
                    glyphs: list[PageObject] = []
                    page_text = ""
                    text_page = page.get_textpage()
                    try:
                        page_text = (
                            pdf_pages[page_index].extract_text() or ""
                            if self.text_source == "pypdf"
                            else text_page.get_text_range()
                        )
                        for source_order in range(text_page.count_chars()):
                            x0, y0, x1, y1 = map(float, text_page.get_charbox(source_order))
                            text = text_page.get_text_range(source_order, 1)
                            glyph = PageObject(
                                kind="glyph",
                                bbox=Rect(x0 - media_left, media_top - y1,
                                          x1 - media_left, media_top - y0),
                                source_order=source_order,
                                text=text,
                                metadata=(("backend", self.name),),
                            )
                            objects.append(glyph)
                            glyphs.append(glyph)
                    finally:
                        text_page.close()
                    # PDFium's glyph boxes omit portions of advance widths,
                    # so a small backend-normalization allowance is needed.
                    objects.extend(_group_glyph_words(glyphs, x_tolerance=2.5))
                    for source_order, raw in enumerate(page.get_objects()):
                        if getattr(raw, "type", None) == 1:  # text object already represented by glyphs
                            continue
                        bounds = raw.get_bounds()
                        if bounds is None:
                            continue
                        x0, y0, x1, y1 = map(float, bounds)
                        path = []
                        if raw.type == 2:
                            from ctypes import byref, c_float
                            from pypdfium2 import raw as pdfium_raw

                            matrix = raw.get_matrix()
                            for segment_index in range(pdfium_raw.FPDFPath_CountSegments(raw.raw)):
                                segment = pdfium_raw.FPDFPath_GetPathSegment(raw.raw, segment_index)
                                segment_x, segment_y = c_float(), c_float()
                                if not pdfium_raw.FPDFPathSegment_GetPoint(
                                    segment, byref(segment_x), byref(segment_y)
                                ):
                                    continue
                                segment_type = pdfium_raw.FPDFPathSegment_GetType(segment)
                                command = {2: "m", 0: "l", 1: "c"}.get(segment_type, "?")
                                # Apply the object's CTM in PDF bottom-left
                                # coordinates, then normalize to top-left.
                                pdf_x = matrix.a * segment_x.value + matrix.c * segment_y.value + matrix.e
                                pdf_y = matrix.b * segment_x.value + matrix.d * segment_y.value + matrix.f
                                path.append((command, (pdf_x - media_left, media_top - pdf_y)))
                                if pdfium_raw.FPDFPathSegment_GetClose(segment):
                                    path.append(("h", ()))
                        objects.append(PageObject(
                            kind="curve" if raw.type == 2 else "image" if raw.type == 3 else "object",
                            bbox=Rect(x0 - media_left, media_top - y1,
                                      x1 - media_left, media_top - y0),
                            source_order=source_order,
                            metadata=(("backend", self.name), ("pdfium_object_type", int(raw.type)),
                                      ("path", tuple(path))),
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
    """Read PDF pages into the intrinsic model using an explicit or selected backend."""
    if not isinstance(pdf_bytes, bytes) or not pdf_bytes.startswith(b"%PDF-"):
        raise ValueError("pdf_bytes must contain a PDF document")
    selected_backend = backend or _active_backend.get() or PdfPlumberBackend()
    return selected_backend.read(pdf_bytes, page_indices)


@contextmanager
def use_pdf_backend(backend: PdfGeometryBackend) -> Iterator[None]:
    """Select a geometry backend for extractors in this context.

    This lets form extractors stay backend-neutral: they call
    :func:`read_pdf_geometry` without carrying a library-specific argument.
    The selection is isolated to the current thread or async context and is
    restored after the block, including on exceptions.
    """
    if not callable(getattr(backend, "read", None)):
        raise TypeError("backend must provide a read(pdf_bytes, page_indices) method")
    token = _active_backend.set(backend)
    try:
        yield
    finally:
        _active_backend.reset(token)
