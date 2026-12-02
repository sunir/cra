"""Backend-neutral raster pages for scan and visual-layout analysis.

Text and vector extraction use :mod:`cra_forms.pdf_geometry`. Raster rendering
is a separate capability because PDFs with embedded scans and fillable vector
pages benefit from different renderers.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
import json
import shutil
import subprocess
import threading
from typing import Iterator, Protocol

from PIL import Image


_PDFIUM_RENDER_LOCK = threading.RLock()


@dataclass(frozen=True, slots=True)
class RasterPage:
    """A grayscale page image paired with its PDF point dimensions."""

    page_index: int
    width_points: float
    height_points: float
    pixel_width: int
    pixel_height: int
    grayscale: bytes
    scale: float
    backend: str
    backend_version: str


class PdfRasterBackend(Protocol):
    """Minimal interface implemented by raster engines."""

    name: str
    version: str

    def render(
        self, pdf_bytes: bytes, page_index: int, *, scale: float = 2.0,
        include_annotations: bool = False,
    ) -> RasterPage: ...


class PdfiumRasterBackend:
    """Render a PDF page with PDFium through the permissively licensed binding."""

    name = "pypdfium2"

    @property
    def version(self) -> str:
        from importlib.metadata import version

        return version("pypdfium2")

    def render(
        self, pdf_bytes: bytes, page_index: int, *, scale: float = 2.0,
        include_annotations: bool = False,
    ) -> RasterPage:
        import pypdfium2 as pdfium

        if page_index < 0 or scale <= 0:
            raise ValueError("page_index must be nonnegative and scale must be positive")
        with _PDFIUM_RENDER_LOCK:
            document = pdfium.PdfDocument(pdf_bytes)
            try:
                if include_annotations:
                    # PDFium suppresses interactive widgets unless form support
                    # is initialized, even when annotation drawing is requested.
                    document.init_forms()
                if page_index >= len(document):
                    raise ValueError(f"PDF page {page_index} is missing")
                page = document[page_index]
                try:
                    width, height = map(float, page.get_size())
                    if include_annotations:
                        bitmap = page.render(
                            scale=scale, grayscale=True, may_draw_forms=True, draw_annots=True,
                        )
                    else:
                        bitmap = page.render(scale=scale, grayscale=True)
                    image = bitmap.to_pil().convert("L")
                    return RasterPage(page_index, width, height, image.width, image.height,
                                      image.tobytes(), scale, self.name, self.version)
                finally:
                    page.close()
            finally:
                document.close()


class PdfJsRasterBackend:
    """Render with PDF.js and node-canvas from the repository tool package.

    This adapter is optional at runtime. It needs Node.js and the packages in
    ``tools/pdfjs-xfa-renderer``; callers can keep PDFium as their default.
    """

    name = "pdfjs-dist"

    def __init__(self, *, node: str = "node", helper: Path | None = None):
        self.node = node
        self.helper = helper or (
            Path(__file__).resolve().parents[1]
            / "tools/pdfjs-xfa-renderer/render_raster_page.mjs"
        )

    @property
    def available(self) -> bool:
        package_root = self.helper.parent / "node_modules"
        return bool(
            shutil.which(self.node)
            and self.helper.is_file()
            and (package_root / "pdfjs-dist/legacy/build/pdf.mjs").is_file()
            and (package_root / "@napi-rs/canvas/index.js").is_file()
        )

    @property
    def version(self) -> str:
        package_path = self.helper.parent / "node_modules/pdfjs-dist/package.json"
        if not package_path.is_file():
            return "unavailable"
        return str(json.loads(package_path.read_text(encoding="utf-8"))["version"])

    def render(
        self, pdf_bytes: bytes, page_index: int, *, scale: float = 2.0,
        include_annotations: bool = False,
    ) -> RasterPage:
        if page_index < 0 or scale <= 0:
            raise ValueError("page_index must be nonnegative and scale must be positive")
        if include_annotations:
            raise NotImplementedError("PDF.js raster backend does not render interactive annotations")
        if not self.helper.is_file():
            raise FileNotFoundError(f"PDF.js raster helper is missing: {self.helper}")
        package_root = self.helper.parent
        try:
            completed = subprocess.run(
                [self.node, str(self.helper), str(page_index), str(scale)],
                input=pdf_bytes, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                cwd=package_root, check=False,
            )
        except OSError as exc:
            raise RuntimeError(f"could not launch PDF.js renderer: {exc}") from exc
        if completed.returncode:
            detail = completed.stderr.decode("utf-8", errors="replace")[-2000:]
            raise RuntimeError(f"PDF.js renderer exited {completed.returncode}: {detail}")
        stderr_lines = completed.stderr.decode("utf-8", errors="replace").splitlines()
        metadata = next((line.removeprefix("CRA_RASTER_META ") for line in stderr_lines
                         if line.startswith("CRA_RASTER_META ")), None)
        if metadata is None:
            raise RuntimeError("PDF.js renderer did not report page dimensions")
        dimensions = json.loads(metadata)
        with Image.open(BytesIO(completed.stdout)) as source:
            image = source.convert("L")
            width_points = float(dimensions["widthPoints"])
            height_points = float(dimensions["heightPoints"])
            return RasterPage(page_index, width_points, height_points, image.width, image.height,
                              image.tobytes(), scale, self.name, self.version)


_active_backend: ContextVar[PdfRasterBackend | None] = ContextVar(
    "cra_pdf_raster_backend", default=None,
)


def render_pdf_raster(
    pdf_bytes: bytes,
    page_index: int,
    *,
    scale: float = 2.0,
    include_annotations: bool = False,
    backend: PdfRasterBackend | None = None,
) -> RasterPage:
    """Render a PDF page through the explicit or context-selected backend."""
    if not isinstance(pdf_bytes, bytes) or not pdf_bytes.startswith(b"%PDF-"):
        raise ValueError("pdf_bytes must contain a PDF document")
    selected = backend or _active_backend.get() or PdfiumRasterBackend()
    if include_annotations:
        return selected.render(
            pdf_bytes, page_index, scale=scale, include_annotations=True,
        )
    return selected.render(pdf_bytes, page_index, scale=scale)


@contextmanager
def use_pdf_raster_backend(backend: PdfRasterBackend) -> Iterator[None]:
    """Select the raster engine for extractors without passing it per form."""
    if not callable(getattr(backend, "render", None)):
        raise TypeError("backend must provide render(pdf_bytes, page_index, scale=...)")
    token = _active_backend.set(backend)
    try:
        yield
    finally:
        _active_backend.reset(token)
